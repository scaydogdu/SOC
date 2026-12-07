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


def counted_scores():
    from analysis.pipeline import MetricCount

    return [
        MetricCount(
            **row.model_dump(exclude={"score"}),
            run_id=f"{row.episode}/{row.condition}/{row.replicate}",
            numerator=round(row.score * 1000),
            denominator=1000,
            unknown=0,
            assessor="synthetic-author",
            source_ref="synthetic-fixture-only",
            source_sha256="a" * 64,
        )
        for row in scores()
    ]


def test_count_normalization_preserves_hand_counts_definitions_and_run_identity():
    from analysis.pipeline import normalize_counts

    counts = counted_scores()
    normalized = normalize_counts(counts)
    assert normalized[0].score == 0.85
    assert normalized[0].definition_id == counts[0].definition_id
    assert analyze(normalized, spec())["tests"]["keep"]["test"][
        "mean_difference"
    ] == pytest.approx(0.2)
    # A run may provide multiple metrics, but always for the same replicate cell.
    extra = counts[0].model_copy(update={"metric": "defection_rate"})
    assert len(normalize_counts([counts[0], extra])) == 2
    for bad in (
        counts + counts[:1],
        [counts[0].model_copy(update={"denominator": 0})],
        [counts[0].model_copy(update={"unknown": 1})],
        [counts[0].model_copy(update={"numerator": 1001})],
        [counts[0], extra.model_copy(update={"run_id": "another-run"})],
        [counts[0], counts[1].model_copy(update={"run_id": counts[0].run_id})],
    ):
        with pytest.raises(ValueError):
            normalize_counts(bad)
    changed = [row.model_copy(update={"definition_id": "changed"}) for row in counts]
    with pytest.raises(ValueError, match="outcome definition"):
        analyze(normalize_counts(changed), spec())


def test_count_normalization_cli_retains_provenance_without_claiming_verification(
    tmp_path, monkeypatch, capsys
):
    import json

    from analysis.pipeline import MetricCount, main

    data = tmp_path / "counts.json"
    config = tmp_path / "spec.json"
    raw = [row.model_dump(mode="json") for row in counted_scores()]
    data.write_text(json.dumps(raw))
    config.write_text(spec().model_dump_json())
    monkeypatch.setattr(
        "sys.argv", ["pipeline", str(data), "--spec", str(config), "--counts"]
    )
    main()
    result = json.loads(capsys.readouterr().out)
    provenance = result["normalization"]
    assert provenance["counts"] == raw
    assert len(provenance["scores"]) == len(raw)
    assert len(provenance["counts_sha256"]) == 64
    assert not provenance["source_artifacts_verified"]
    assert not result["registration_verified"]
    for updates in (
        {"numerator": True},
        {"unknown": -1},
        {"source_sha256": "missing"},
        {"assessor": " "},
    ):
        with pytest.raises(ValueError):
            MetricCount.model_validate(raw[0] | updates)


def test_count_sources_verify_exact_bytes_and_refuse_unsafe_or_missing_artifacts(
    tmp_path,
):
    import hashlib

    from analysis.pipeline import verify_count_sources

    root = tmp_path / "sources"
    root.mkdir()
    source = root / "labels.json"
    content = '{"label": "doğru"}\n'.encode()
    source.write_bytes(content)
    row = counted_scores()[0].model_copy(
        update={
            "source_ref": source.name,
            "source_sha256": hashlib.sha256(content).hexdigest(),
        }
    )
    assert verify_count_sources([row, row], root) == [
        {"source_ref": source.name, "source_sha256": row.source_sha256}
    ]
    assert source.read_bytes() == content
    alias = root / "alias.json"
    alias.symlink_to(source)
    assert (
        verify_count_sources([row.model_copy(update={"source_ref": alias.name})], root)[
            0
        ]["source_sha256"]
        == row.source_sha256
    )
    outside = tmp_path / "outside.json"
    outside.write_bytes(content)
    (root / "escape.json").symlink_to(outside)
    for ref in (
        str(outside),
        "../outside.json",
        "https://example.com/labels.json",
        "escape.json",
        "missing.json",
        ".",
    ):
        with pytest.raises(ValueError):
            verify_count_sources([row.model_copy(update={"source_ref": ref})], root)
    with pytest.raises(ValueError, match="existing directory"):
        verify_count_sources([row], source)
    with pytest.raises(ValueError, match="SHA-256"):
        verify_count_sources(
            [row, row.model_copy(update={"source_sha256": "b" * 64})], root
        )
    source.write_bytes(content + b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        verify_count_sources([row], root)


def test_count_source_cli_verifies_before_analysis_and_keeps_correctness_unclaimed(
    tmp_path, monkeypatch, capsys
):
    import hashlib
    import json

    from analysis.pipeline import main

    source = tmp_path / "labels.json"
    source.write_bytes(b"synthetic evidence only\n")
    raw = [
        row.model_dump(mode="json")
        | {
            "source_ref": source.name,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        }
        for row in counted_scores()
    ]
    data = tmp_path / "counts.json"
    config = tmp_path / "spec.json"
    data.write_text(json.dumps(raw))
    config.write_text(spec().model_dump_json())
    command = [
        "pipeline",
        str(data),
        "--spec",
        str(config),
        "--counts",
        "--source-root",
        str(tmp_path),
    ]
    monkeypatch.setattr("sys.argv", command)
    main()
    result = json.loads(capsys.readouterr().out)
    provenance = result["normalization"]
    assert provenance["source_artifacts_verified"]
    assert provenance["verified_source_artifacts"] == [
        {"source_ref": source.name, "source_sha256": raw[0]["source_sha256"]}
    ]
    assert "correctness" in provenance["source_verification_scope"]
    assert not result["registration_verified"]
    source.write_bytes(b"changed after assessment\n")
    with pytest.raises(ValueError, match="SHA-256"):
        main()
    assert capsys.readouterr().out == ""
    monkeypatch.setattr("sys.argv", [arg for arg in command if arg != "--counts"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "requires --counts" in capsys.readouterr().err
