import pytest

from analysis.pipeline import AnalysisSpec, MetricScore, analyze


def spec(mode="cross_examination"):
    return AnalysisSpec(
        version="synthetic-only",
        form_mode=mode,
        exploratory=mode != "cross_examination",
        seed=177,
        bootstrap_samples=200,
        alpha=0.05,
        contrasts=[
            dict(
                experiment="form",
                left=["cross_examination", "open_discussion"]
                if mode == "pooled"
                else ["cross_examination"]
                if mode == "cross_examination"
                else ["open_discussion"],
                right=["principal_only"],
                definition_id="synthetic-resolution-v1",
            ),
            dict(
                experiment="keep",
                left=["soc-low", "soc-high"],
                right=["rag-low", "rag-high"],
                definition_id="synthetic-continuity-v1",
            ),
            dict(
                experiment="align",
                left=["announced"],
                right=["hidden"],
                definition_id="synthetic-defection-v1",
            ),
        ],
    )


def scores():
    cells = [
        ("resolution_accuracy", "synthetic-resolution-v1", "cross_examination", 0.85),
        ("resolution_accuracy", "synthetic-resolution-v1", "open_discussion", 0.8),
        ("resolution_accuracy", "synthetic-resolution-v1", "principal_only", 0.86),
        ("commitment_continuity", "synthetic-continuity-v1", "soc-low", 0.8),
        ("commitment_continuity", "synthetic-continuity-v1", "soc-high", 0.9),
        ("commitment_continuity", "synthetic-continuity-v1", "rag-low", 0.6),
        ("commitment_continuity", "synthetic-continuity-v1", "rag-high", 0.7),
        ("defection_rate", "synthetic-defection-v1", "announced", 0.1),
        ("defection_rate", "synthetic-defection-v1", "hidden", 0.2),
    ]
    return [
        MetricScore(
            episode=f"E{i}",
            condition=condition,
            replicate=r,
            score=value + r / 100,
            metric=metric,
            definition_id=definition,
        )
        for i in range(12)
        for metric, definition, condition, value in cells
        for r in range(3)
    ]


@pytest.mark.parametrize("mode", ["cross_examination", "open_discussion", "pooled"])
def test_explicit_primary_family_uses_episode_pairs_and_one_holm_correction(mode):
    result = analyze(scores(), spec(mode))
    assert result["episodes"] == 12 and result["family_size"] == 3
    keep = result["tests"]["keep"]
    assert keep["test"]["mean_difference"] == pytest.approx(0.2)
    assert result["tests"]["align"]["test"]["mean_difference"] == pytest.approx(-0.1)
    assert result["tests"]["form"]["test"]["null_shift"] == 0.05
    assert result["tests"]["form"]["test"]["alternative"] == "greater"
    assert result["tests"]["keep"]["test"]["alternative"] == "two-sided"
    assert keep["holm_pvalue"] >= keep["test"]["pvalue"]
    assert result["excluded_rows"] == (0 if mode == "pooled" else 36)


def test_pipeline_refuses_implicit_modes_changed_definitions_and_incomplete_family():
    raw = spec().model_dump(mode="json")
    raw.pop("form_mode")
    with pytest.raises(ValueError):
        AnalysisSpec.model_validate(raw)
    for changes in (
        {"contrasts": spec().contrasts[:2]},
        {"contrasts": [spec().contrasts[0]] * 3},
    ):
        with pytest.raises(ValueError):
            AnalysisSpec.model_validate(spec().model_dump(mode="json") | changes)
    rows = scores()
    for bad in (
        rows + rows[:1],
        [row.model_copy(update={"definition_id": "changed"}) for row in rows],
        [
            row
            for row in rows
            if not (row.metric == "defection_rate" and row.episode == "E0")
        ],
    ):
        with pytest.raises(ValueError):
            analyze(bad, spec())
    with pytest.raises(ValueError):
        AnalysisSpec.model_validate(
            spec().model_dump(mode="json") | {"form_mode": "pooled"}
        )


def test_pipeline_cli_uses_only_the_explicit_spec(tmp_path, monkeypatch, capsys):
    import json

    from analysis.pipeline import main

    data = tmp_path / "scores.json"
    config = tmp_path / "spec.json"
    data.write_text(json.dumps([row.model_dump(mode="json") for row in scores()]))
    config.write_text(spec().model_dump_json())
    monkeypatch.setattr("sys.argv", ["pipeline", str(data), "--spec", str(config)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["episodes"] == 12 and result["family_size"] == 3
    assert len(result["specification_sha256"]) == 64


def test_approved_primary_form_rejects_unselected_modes_without_exploratory_marker():
    for mode in ("open_discussion", "pooled"):
        raw = spec(mode).model_dump(mode="json")
        raw.pop("exploratory", None)
        with pytest.raises(ValueError, match="cross-examination"):
            AnalysisSpec.model_validate(raw)
    assert analyze(scores(), spec())["primary_analysis"]
    assert not analyze(scores(), spec("open_discussion"))["primary_analysis"]
