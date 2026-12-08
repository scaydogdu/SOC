"""Pinned provider-count measurements; no text-generation endpoint is called."""

import argparse
import asyncio
import json
import os
import tempfile
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import quote

import httpx
from pydantic import Field, model_validator

from soc.cooperation.standing import CooperationPolicy, Standing
from soc.episode import NonBlank, Record
from soc.providers.client import configured_credentials, ensure_no_credentials

type Family = Literal["openai", "anthropic", "google"]
VERSIONS = {"openai": "v1", "anthropic": "2023-06-01", "google": "v1beta"}


def endpoint(family: Family, model: str) -> str:
    if family == "openai":
        return "https://api.openai.com/v1/responses/input_tokens"
    if family == "anthropic":
        return "https://api.anthropic.com/v1/messages/count_tokens"
    return f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:countTokens"


def text_hash(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class CountReceipt(Record):
    text_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    total_tokens: int = Field(ge=0)


class CountArchive(Record):
    schema_version: Literal[1] = 1
    family: Family
    model: NonBlank
    endpoint: NonBlank
    api_version: NonBlank
    baseline_tokens: int = Field(ge=0)
    receipts: list[CountReceipt]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            self.endpoint != endpoint(self.family, self.model)
            or self.api_version != VERSIONS[self.family]
        ):
            raise ValueError("count endpoint/version must match the generation adapter")
        if len({row.text_sha256 for row in self.receipts}) != len(self.receipts):
            raise ValueError("duplicate token-count receipt")
        if any(row.total_tokens < self.baseline_tokens for row in self.receipts):
            raise ValueError("provider token count is below the fixed baseline")
        return self

    @property
    def identifier(self) -> str:
        return f"provider-counts:{self.family}:{self.api_version}"

    def count(self, text: str) -> int:
        if not text:
            return 0
        identity = text_hash(text)
        for row in self.receipts:
            if row.text_sha256 == identity:
                return row.total_tokens - self.baseline_tokens
        raise MissingCount(self.model, text)

    def audit(self) -> dict[str, str]:
        return {
            "provider_model": self.model,
            "provider_family": self.family,
            "count_endpoint": self.endpoint,
            "count_api_version": self.api_version,
            "count_scope": "incremental-system-request; fixed user '.' baseline removed",
        }


class MissingCount(ValueError):
    def __init__(self, model: str, text: str) -> None:
        self.model, self.text = model, text
        super().__init__(
            f"missing provider count for {model}, text SHA-256 {text_hash(text)}"
        )


async def collect_counts(
    http: httpx.AsyncClient,
    family: Family,
    model: str,
    texts: list[str],
    *,
    api_key: str,
) -> CountArchive:
    """Use a fixed valid user envelope and subtract its empty-system baseline.

    Records are measurement inputs, not generation calls or proof of provider
    equivalence. The system assembly is measured independently by the renderer.
    Authentication is header-only and never enters receipt files.
    """
    if not api_key.strip():
        raise ValueError("provider token counts require a configured key")
    ensure_no_credentials((*configured_credentials(), api_key), model)
    url = endpoint(family, model)
    headers = (
        {"authorization": f"Bearer {api_key}"}
        if family == "openai"
        else {"x-api-key": api_key, "anthropic-version": VERSIONS[family]}
        if family == "anthropic"
        else {"x-goog-api-key": api_key}
    )

    async def count(text: str) -> int:
        ensure_no_credentials((*configured_credentials(), api_key), text)
        user = {"role": "user", "content": "."}
        if family == "openai":
            body: dict[str, object] = {
                "model": model,
                "input": ([{"role": "system", "content": text}] if text else [])
                + [user],
            }
        elif family == "anthropic":
            body = {"model": model, "messages": [user]}
            if text:
                body["system"] = text
        else:
            content: dict[str, object] = {
                "model": f"models/{model}",
                "contents": [{"role": "user", "parts": [{"text": "."}]}],
            }
            body = {"generateContentRequest": content}
            if text:
                content["systemInstruction"] = {"parts": [{"text": text}]}
        response = await http.post(url, json=body, headers=headers)
        if not response.is_success:
            raise ValueError(
                f"provider token count failed: {family} HTTP {response.status_code}"
            )
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("provider returned an invalid count response")
        value = payload.get("totalTokens" if family == "google" else "input_tokens")
        if type(value) is not int or value < 0:
            raise ValueError("provider returned an invalid token count")
        return value

    baseline = await count("")
    receipts = [
        CountReceipt(text_sha256=text_hash(text), total_tokens=await count(text))
        for text in dict.fromkeys(texts)
        if text
    ]
    return CountArchive(
        family=family,
        model=model,
        endpoint=url,
        api_version=VERSIONS[family],
        baseline_tokens=baseline,
        receipts=receipts,
    )


class PreparationJob(Record):
    policy: CooperationPolicy
    states: list[Standing] = Field(min_length=1)
    instructions: list[NonBlank] = Field(min_length=1)
    section_tokens: int = Field(default=1024, ge=1, le=4096)
    maximum_receipts: int = Field(default=1000, ge=1)


async def prepare_counts(
    http: httpx.AsyncClient,
    family: Family,
    model: str,
    job: PreparationJob,
    *,
    api_key: str,
) -> CountArchive:
    """Bounded preparation measures both variants, not runtime generations."""
    from soc.cooperation.prompts import PromptPolicy, PromptRenderer, TokenizerSpec

    archive = await collect_counts(http, family, model, [], api_key=api_key)
    records: dict[str, CountReceipt] = {}
    with tempfile.TemporaryDirectory(prefix="soc-count-preparation-") as temporary:
        path = Path(temporary) / "counts.json"
        for _ in range(job.maximum_receipts + 1):
            current = archive.model_copy(update={"receipts": list(records.values())})
            payload = current.model_dump_json()
            path.write_text(payload, encoding="utf-8")
            settings = PromptPolicy(
                section_tokens=job.section_tokens,
                tokenizers={
                    model: TokenizerSpec(
                        path=str(path),
                        sha256=text_hash(payload),
                        identifier=current.identifier,
                    )
                },
            )
            try:
                renderer = PromptRenderer(settings, job.policy)
                for state in job.states:
                    pair = renderer.pair(model, state)
                    for instruction in job.instructions:
                        renderer.system(model, instruction, pair, "hidden")
                return current
            except MissingCount as missing:
                if len(records) >= job.maximum_receipts:
                    raise ValueError(
                        "provider count preparation exceeded its receipt limit"
                    ) from None
                measured = await collect_counts(
                    http, family, model, [missing.text], api_key=api_key
                )
                if measured.baseline_tokens != archive.baseline_tokens:
                    raise ValueError(
                        "provider count baseline changed during preparation"
                    ) from None
                records.update({row.text_sha256: row for row in measured.receipts})
    raise ValueError("provider count preparation did not converge")


async def _main(args: argparse.Namespace) -> int:
    if args.output.exists():
        raise ValueError("count collection must preserve existing measurement archives")
    job = (
        PreparationJob.model_validate_json(args.input.read_bytes())
        if getattr(args, "prepare_prompts", False)
        else None
    )
    texts = (
        [] if job is not None else json.loads(args.input.read_text(encoding="utf-8"))
    )
    if not isinstance(texts, list) or not all(isinstance(row, str) for row in texts):
        raise ValueError("count preparation input must be a JSON array of system texts")
    names = {
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "google": "GEMINI_API_KEY",
    }
    key = os.environ.get(names[args.family], "")
    if args.family == "google" and not key:
        key = os.environ.get("GOOGLE_API_KEY", "")
    async with httpx.AsyncClient(timeout=60) as http:
        archive = (
            await prepare_counts(http, args.family, args.model, job, api_key=key)
            if job is not None
            else await collect_counts(http, args.family, args.model, texts, api_key=key)
        )
    payload = archive.model_dump_json(indent=2) + "\n"
    ensure_no_credentials(configured_credentials(), payload)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(payload)
    print(
        json.dumps(
            {
                "identifier": archive.identifier,
                "sha256": text_hash(payload),
                "receipts": len(archive.receipts),
            }
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--family", choices=list(VERSIONS), required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--prepare-prompts", action="store_true")
    parser.add_argument("--record-provider-counts", required=True, action="store_true")
    return asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
