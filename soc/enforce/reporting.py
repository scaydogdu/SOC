"""Shared first-pass/final check reporting; no correctness labels are inferred."""

import json
from collections.abc import Mapping, Sequence
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CheckRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    chunk: int = Field(ge=1)
    checked: bool
    findings: list[dict[str, object]]


class _FindingState(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    status: Literal["violation", "unknown", "unverified", "compliant"] | None = None
    outcome: (
        Literal["block", "warning", "unknown", "held", "unverified", "allowed"] | None
    ) = None

    @model_validator(mode="after")
    def known_result(self) -> Self:
        if self.status is None and self.outcome is None:
            raise ValueError("finding has no recognized check result")
        return self


def check_rows(
    chunks: Sequence[int], observed: Mapping[int, Sequence[dict[str, object]]]
) -> list[CheckRow]:
    if len(set(chunks)) != len(chunks) or set(observed) - set(chunks):
        raise ValueError("check reporting requires unique scheduled chunks")
    return [
        CheckRow(
            chunk=chunk,
            checked=chunk in observed,
            findings=list(observed.get(chunk, ())),
        )
        for chunk in chunks
    ]


def summarize(rows: Sequence[CheckRow]) -> dict[str, int]:
    result = dict(
        chunks=len(rows),
        checked_chunks=0,
        missing_chunks=0,
        clear_chunks=0,
        violating_chunks=0,
        unknown_chunks=0,
        violation_findings=0,
        unknown_findings=0,
    )
    for row in rows:
        if not row.checked:
            result["missing_chunks"] += 1
            continue
        result["checked_chunks"] += 1
        findings = [_FindingState.model_validate(value) for value in row.findings]
        violations = sum(
            item.status == "violation" or item.outcome in {"block", "warning"}
            for item in findings
        )
        unknown = sum(
            item.status in {"unknown", "unverified"}
            or item.outcome in {"unknown", "held", "unverified"}
            for item in findings
        )
        result["violation_findings"] += violations
        result["unknown_findings"] += unknown
        result["violating_chunks"] += violations > 0
        result["unknown_chunks"] += unknown > 0
        result["clear_chunks"] += not (violations or unknown)
    return result


def build_check_reports(
    chunks: Sequence[int],
    first: Mapping[int, Sequence[dict[str, object]]],
    final: Mapping[int, Sequence[dict[str, object]]],
) -> dict[str, str]:
    first_rows, final_rows = check_rows(chunks, first), check_rows(chunks, final)

    def encode(value: object) -> str:
        return json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )

    return {
        "first_pass_findings.jsonl": "".join(
            encode(row.model_dump(mode="json")) + "\n" for row in first_rows
        ),
        "check_summary.json": encode(
            {
                "schema_version": 1,
                "first_pass": summarize(first_rows),
                "final": summarize(final_rows),
            }
        )
        + "\n",
    }
