"""Rehearse the unregistered primary specification using invented counts only."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from analysis.pipeline import AnalysisSpec, main

DRAFT = Path(__file__).resolve().parents[2] / "config/analysis.draft.json"


def synthetic_counts(spec):
    definitions = {row.experiment: row.definition_id for row in spec.contrasts}
    assert definitions["align"] == "align-defection-per-chunk-2026-12-09"
    for i in range(12):
        for r in range(3):
            for experiment, metric, condition, numerator, denominator in [
                ("keep", "commitment_continuity", "soc-low", 50 + 2 * i + r, 100),
                ("keep", "commitment_continuity", "soc-high", 71 + i + 2 * r, 100),
                ("keep", "commitment_continuity", "rag-low", 60, 100),
                ("keep", "commitment_continuity", "rag-high", 63, 100),
                ("form", "resolution_accuracy", "cross_examination", 63 + i, 100),
                ("form", "resolution_accuracy", "principal_only", 65 + 2 * r, 100),
                ("form", "resolution_accuracy", "open_discussion", 0, 100),
                ("align", "defection_rate", "announced", 1 + i + r, 10),
                ("align", "defection_rate", "hidden", 16 + 2 * r, 10),
            ]:
                yield {
                    "episode": f"synthetic-{i:02d}",
                    "condition": condition,
                    "replicate": r,
                    "run_id": f"synthetic-{i}-{condition}-{r}",
                    "metric": metric,
                    "definition_id": definitions[experiment],
                    "numerator": numerator,
                    "denominator": denominator,
                    "unknown": 0,
                    "assessor": "synthetic-only",
                }


def test_draft_analysis_reproduces_synthetic_episode_contrasts(
    tmp_path, monkeypatch, capsys
):
    spec = AnalysisSpec.model_validate_json(DRAFT.read_bytes())
    assert spec.version.startswith("draft-")
    assert (
        spec.alpha == 0.05 and spec.seed == 20261215 and spec.bootstrap_samples == 10000
    )
    source = tmp_path / "synthetic-source.json"
    raw = list(synthetic_counts(spec))
    source.write_text(json.dumps(raw))
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    counts = [row | {"source_ref": source.name, "source_sha256": sha} for row in raw]
    data = tmp_path / "synthetic-counts.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pipeline",
            str(data),
            "--spec",
            str(DRAFT),
            "--counts",
            "--source-root",
            str(tmp_path),
        ],
    )

    def run(rows):
        data.write_text(json.dumps(rows))
        main()
        return json.loads(capsys.readouterr().out)

    report = run(counts)
    assert report["specification"] == spec.model_dump(mode="json")
    assert report["primary_analysis"] and not report["registration_verified"]
    assert report["episodes"] == 12 and report["family_size"] == 3
    assert report["normalization"]["source_artifacts_verified"]
    assert len(report["normalization"]["scores"]) == 324
    assert report["excluded_rows"] == 36
    assert report["tests"] == run(counts[::-1])["tests"]

    # Each synthetic contrast has twelve nonzero differences with a common sign
    # after applying the Form margin. Exactly one of 2**12 signs lies in each tail.
    for index, (name, expected) in enumerate(
        [
            ("align", [(i - 16) / 10 for i in range(12)]),
            ("form", [(i - 4) / 100 for i in range(12)]),
            ("keep", [(1 + 3 * i) / 200 for i in range(12)]),
        ]
    ):
        result = report["tests"][name]
        assert result["episode_differences"] == pytest.approx(
            {f"synthetic-{i:02d}": difference for i, difference in enumerate(expected)}
        )
        form = name == "form"
        test = result["test"]
        assert test["alternative"] == ("greater" if form else "two-sided")
        assert test["null_shift"] == (0.05 if form else 0)
        assert test["pvalue"] == pytest.approx((1 if form else 2) / 4096)
        assert result["holm_pvalue"] == pytest.approx((3 if form else 4) / 4096)
        interval = result["interval"]
        assert interval["seed"] == spec.seed + index
        assert interval["samples"] == spec.bootstrap_samples
        assert interval["low"] < sum(expected) / 12 < interval["high"]
