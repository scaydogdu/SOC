"""Recorded judge execution with independent scores and strict replay support.

The CLI is replay-only. Recording callers supply a configured ModelClient through
existing live authorization/probe/budget gates; tests supply fake routes only.
"""

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from eval.judges import Panel, judge_messages
from eval.scoring import Assessment, Prepared, evaluate, prepare
from soc.episode import Record, read_yaml
from soc.orchestrator.journal import run_lock
from soc.orchestrator.prompts import digest, json_text
from soc.orchestrator.runner import _write
from soc.providers.cache import ResponseCache
from soc.providers.client import (
    CacheMiss,
    ModelClient,
    Price,
    RunLimits,
    configured_credentials,
    ensure_no_credentials,
)
from soc.providers.models import Mode, Outcome, ProviderRequestError, Request


class JudgeReply(Record):
    correct: bool | None


class JudgeCall(Record):
    run_id: str
    item_id: str
    family: str
    model: str
    outcome: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


class PanelResult(Record):
    job_id: str
    panel_sha256: str
    assessments: list[Assessment]
    calls: list[JudgeCall]
    scores: list[dict[str, object]]


async def judge_runs(
    runs: Sequence[Prepared], panel: Panel, client: ModelClient
) -> PanelResult:
    if not runs or len({run.run_id for run in runs}) != len(runs):
        raise ValueError("judge batch requires nonempty unique run IDs")
    if client.tokens:
        raise ValueError("judge batch requires a fresh model client")
    for judge in panel.judges:
        if judge.model not in client.prices:
            raise ValueError("every judge needs a configured price")
        if (
            client.mode is not Mode.REPLAY
            and client.route_family(judge.model) != judge.family
        ):
            raise ValueError("judge routes must match configured families")
    messages = {
        (run.run_id, item.id): judge_messages(item.context, panel)
        for run in runs
        for item in run.items
    }
    binding = json_text(
        {
            "panel": panel.model_dump(mode="json"),
            "inputs": [digest(run.model_dump_json()) for run in runs],
            "prompts": [
                digest(json_text([row.model_dump() for row in value]))
                for value in messages.values()
            ],
            "limits": client.limits.model_dump(mode="json"),
            "prices": {
                model: price.model_dump()
                for model, price in sorted(client.prices.items())
            },
            "job_id": client.run_id,
        }
    )
    ensure_no_credentials(configured_credentials(), binding)
    with run_lock(client.run_dir):
        path = client.run_dir / "panel-job.json"
        if path.exists():
            if path.read_text(encoding="utf-8") != binding:
                raise ValueError("judge batch configuration or inputs changed")
        else:
            _write(client.run_dir, path.name, binding)
        client.restore_recorded_usage()
        assessments: list[Assessment] = []
        calls: list[JudgeCall] = []
        scores: list[dict[str, object]] = []
        for run in runs:
            for judge in sorted(panel.judges, key=lambda row: row.family):
                assessor = f"judge:{judge.family}:{judge.model}"
                labels = []
                for item in run.items:
                    correct = None
                    outcome = "missing_output"
                    input_tokens = output_tokens = 0
                    cost = 0.0
                    if not item.missing:
                        call_id = "judge/" + digest(
                            json_text(
                                [
                                    run.run_id,
                                    item.id,
                                    item.context_sha256,
                                    panel.fingerprint,
                                    judge.family,
                                ]
                            )
                        )
                        try:
                            response = await client.generate(
                                Request(
                                    model=judge.model,
                                    effort=panel.effort,
                                    messages=messages[run.run_id, item.id],
                                    schema=JudgeReply,
                                    replicate=0,
                                    run_id=client.run_id,
                                    call_id=call_id,
                                    sampling={
                                        "max_output_tokens": panel.max_output_tokens
                                    },
                                ),
                                recover=True,
                            )
                            outcome = response.reply.outcome.value
                            input_tokens, output_tokens = (
                                response.reply.input_tokens,
                                response.reply.output_tokens,
                            )
                            cost = response.estimated_cost_usd
                            if response.parsed is not None:
                                correct = response.parsed.correct
                        except CacheMiss:
                            outcome = Outcome.CACHE_MISS.value
                        except ProviderRequestError:
                            outcome = "provider_error"
                    label = Assessment(
                        run_id=run.run_id,
                        assessor=assessor,
                        item_id=item.id,
                        context_sha256=item.context_sha256,
                        correct=correct,
                    )
                    labels.append(label)
                    calls.append(
                        JudgeCall(
                            run_id=run.run_id,
                            item_id=item.id,
                            family=judge.family,
                            model=judge.model,
                            outcome=outcome,
                            input_tokens=input_tokens,
                            output_tokens=output_tokens,
                            estimated_cost_usd=cost,
                        )
                    )
                assessments.extend(labels)
                scores.append(evaluate(run, labels, assessor=assessor))
        result = PanelResult(
            job_id=client.run_id,
            panel_sha256=panel.fingerprint,
            assessments=assessments,
            calls=calls,
            scores=scores,
        )
        _write(client.run_dir, "panel-results.json", result.model_dump_json())
        _write(
            client.run_dir,
            "assessments.jsonl",
            "".join(row.model_dump_json() + "\n" for row in assessments),
        )
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument(
        "--prices", type=Path, required=True, help="JSON model-to-Price mapping"
    )
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--private-plants", type=Path)
    args = parser.parse_args()
    if args.private_plants is not None and len(args.runs) != 1:
        parser.error("prepare each planted run with its own private directory")
    config = read_yaml(args.panel, Panel)
    inputs = [
        prepare(args.episode, directory, private_plants=args.private_plants)
        for directory in args.runs
    ]
    prices = {
        model: Price.model_validate(value)
        for model, value in json.loads(args.prices.read_text()).items()
    }
    client = ModelClient(
        run_id=args.job_id,
        run_dir=args.job_dir,
        mode=Mode.REPLAY,
        cache=ResponseCache(args.cache),
        limits=RunLimits(token_cap=0),
        prices=prices,
    )
    print(asyncio.run(judge_runs(inputs, config, client)).model_dump_json())


if __name__ == "__main__":
    main()
