import pytest

from eval.calibration import CalibrationPolicy, calibrate, nominal_alpha
from eval.scoring import Assessment
from tests.scenario.test_all_seed_evaluation import episode, prepare, run
from tests.scenario.test_judge_panel import panel


def test_nominal_alpha_matches_published_binary_and_nominal_examples():
    # Krippendorff's 2011 computational note, examples A and B.
    meg = [False, True, False, False, False, False, False, False, True, False]
    owen = [True, True, True, False, False, True, False, False, False, False]
    assert nominal_alpha(list(zip(meg, owen, strict=True))).value == pytest.approx(
        0.09523809523809523
    )
    ben = "a a b b d c c c e d d a".split()
    gerry = "b a b b b c c c e d d d".split()
    assert nominal_alpha(list(zip(ben, gerry, strict=True))).value == pytest.approx(
        0.6919642857142857
    )


def test_alpha_handles_missing_raters_without_counting_unpairable_values():
    rows = [
        [False, False, False],
        [True, True, False],
        [True, None, None],
        [None, None, None],
    ]
    report = nominal_alpha(rows)
    assert report.value == pytest.approx(3 / 8)
    assert report.pairable_units == 2 and report.paired_ratings == 6
    assert report.missing_ratings == 5
    assert nominal_alpha([]).value is None
    assert nominal_alpha([[True, True]] * 3).value is None  # No variation.
    assert nominal_alpha([[None, True]]).value is None


def policy(**updates):
    return CalibrationPolicy(
        version="test-only",
        author_assessor="human",
        minimum_units=2,
        maximum_unknown_fraction=0,
        author_rule="each",
        categories=["source_fidelity"],
        **updates,
    )


def records(prepared, judges, unknown=False, wrong=False):
    rows = []
    for i, item in enumerate(prepared.items):
        truth = i % 2 == 0
        for assessor in ["human"] + [
            f"judge:{row.family}:{row.model}" for row in judges.judges
        ]:
            value = (
                None
                if unknown and assessor != "human"
                else not truth
                if wrong and assessor.startswith("judge:google:")
                else truth
            )
            rows.append(
                Assessment(
                    run_id=prepared.run_id,
                    assessor=assessor,
                    item_id=item.id,
                    context_sha256=item.context_sha256,
                    correct=value,
                )
            )
    return rows


def test_calibration_keeps_categories_and_author_comparisons_separate(tmp_path):
    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / f"run-{i}", public)) for i in range(4)]
    # Vary author labels across runs so the source criterion has both classes.
    rows = []
    for i, data in enumerate(inputs):
        labels = records(data, panel())
        if i % 2:
            labels = [
                row.model_copy(update={"correct": not row.correct}) for row in labels
            ]
        rows.extend(labels)
    report = calibrate(inputs, panel(), rows, policy())
    assert report["diagnostic_pass"]
    source = report["categories"]["source_fidelity"]
    assert source["among_judges"]["value"] == 1
    assert all(row["value"] == 1 for row in source["against_author"].values())
    bad = [
        row.model_copy(update={"correct": not row.correct})
        if row.assessor.startswith("judge:google:")
        else row
        for row in rows
    ]
    assert not calibrate(inputs, panel(), bad, policy())["diagnostic_pass"]
    unknown = [
        row.model_copy(update={"correct": None})
        if row.assessor.startswith("judge:")
        else row
        for row in rows
    ]
    assert not calibrate(inputs, panel(), unknown, policy())["diagnostic_pass"]


def test_sparse_or_unresolved_data_and_wrong_bindings_cannot_pass_calibration(tmp_path):
    public = episode(tmp_path / "episode")
    data = prepare(public, run(tmp_path / "run", public))
    rows = records(data, panel())
    assert not calibrate([data], panel(), rows, policy())["diagnostic_pass"]
    for changed in (
        {"context_sha256": "0" * 64},
        {"assessor": "unknown"},
        {"run_id": "other"},
        {"item_id": "missing"},
    ):
        with pytest.raises(ValueError):
            calibrate([data], panel(), [rows[0].model_copy(update=changed)], policy())
    with pytest.raises(ValueError, match="duplicate"):
        calibrate([data], panel(), rows + rows[:1], policy())
    with pytest.raises(ValueError):
        calibrate([data, data], panel(), rows, policy())


def test_policy_choices_are_explicit_and_missing_outputs_cannot_pass(tmp_path):
    good = policy()
    for field in ("minimum_units", "maximum_unknown_fraction", "author_rule"):
        raw = good.model_dump(mode="json")
        raw.pop(field)
        with pytest.raises(ValueError):
            CalibrationPolicy.model_validate(raw)
    for change in (
        {"categories": []},
        {"categories": ["source_fidelity"] * 2},
        {"minimum_alpha": 0.5},
    ):
        with pytest.raises(ValueError):
            CalibrationPolicy.model_validate(good.model_dump(mode="json") | change)
    public = episode(tmp_path / "episode")
    data = prepare(public, run(tmp_path / "run", public, "failed", omit=(1, 2, 3, 4)))
    result = calibrate(
        [data], panel(), [], good.model_copy(update={"author_rule": "pooled"})
    )
    assert not result["diagnostic_pass"]
    assert result["categories"]["source_fidelity"]["missing_output_excluded"] == 1
    assert result["categories"]["source_fidelity"]["unknown_fraction"] is None
    with pytest.raises(ValueError, match="independent"):
        calibrate(
            [data],
            panel(),
            [],
            good.model_copy(update={"author_assessor": "judge:openai:openai/flagship"}),
        )
    with pytest.raises(ValueError):
        calibrate([], panel(), [], good)


def test_calibration_cli_accepts_separate_author_and_judge_files(
    tmp_path, monkeypatch, capsys
):
    import json

    import yaml

    from eval.calibration import main

    public = episode(tmp_path / "episode")
    source = run(tmp_path / "run", public)
    data = prepare(public, source)
    labels = records(data, panel())
    config = tmp_path / "panel.yaml"
    config.write_text(yaml.safe_dump(panel().model_dump(mode="json")))
    settings = tmp_path / "policy.yaml"
    settings.write_text(
        yaml.safe_dump(policy().model_dump(mode="json") | {"author_rule": "pooled"})
    )
    author = tmp_path / "author.jsonl"
    judges = tmp_path / "judges.jsonl"
    author.write_text(
        "".join(
            row.model_dump_json() + "\n" for row in labels if row.assessor == "human"
        )
    )
    judges.write_text(
        "".join(
            row.model_dump_json() + "\n" for row in labels if row.assessor != "human"
        )
    )
    args = [
        "calibration",
        str(public),
        str(source),
        "--panel",
        str(config),
        "--policy",
        str(settings),
        "--assessments",
        str(author),
        "--assessments",
        str(judges),
    ]
    monkeypatch.setattr("sys.argv", args)
    main()
    report = json.loads(capsys.readouterr().out)
    assert not report["diagnostic_pass"] and not report["pilot_readiness_certified"]
    assert report["policy"]["author_rule"] == "pooled"
    monkeypatch.setattr(
        "sys.argv",
        args[:3]
        + [str(source)]
        + args[3:]
        + ["--private-plants", str(tmp_path / "private")],
    )
    with pytest.raises(SystemExit):
        main()


@pytest.mark.parametrize(
    ("bindings", "diagnostic"),
    [
        ([], "provide EPISODE RUN... or explicit episode-run bindings"),
        (
            ["episode-a", "run-a", "--episode-run", "episode-b", "run-b"],
            "explicit episode-run bindings cannot be mixed with positional inputs",
        ),
    ],
)
def test_calibration_cli_rejects_missing_or_mixed_bindings(
    bindings, diagnostic, monkeypatch, capsys
):
    from eval.calibration import main

    monkeypatch.setattr(
        "sys.argv",
        [
            "calibration",
            *bindings,
            "--panel",
            "panel.yaml",
            "--policy",
            "policy.yaml",
            "--assessments",
            "assessments.jsonl",
        ],
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert diagnostic in capsys.readouterr().err


def test_calibration_cli_binds_each_run_to_its_episode_and_plant_archive(
    tmp_path, monkeypatch, capsys
):
    import json

    from eval.calibration import main
    from eval.planted import PlantSession
    from tests.scenario.test_all_seed_evaluation import reseal
    from tests.scenario.test_planted_errors import output, plan

    first = episode(tmp_path / "first-episode")
    second = episode(tmp_path / "second-episode")
    brief = (second / "brief.yaml").read_text().replace("implementers", "reviewers")
    reseal(second, "brief.yaml", brief)
    runs = []
    bindings = []
    private_a, private_b = tmp_path / "private-a", tmp_path / "private-b"
    for i, (public, private) in enumerate(
        ((first, None), (second, private_a), (first, private_b))
    ):
        directory = run(tmp_path / f"run-{i}", public)
        if private is None:
            bindings.extend(["--episode-run", str(public), str(directory)])
        else:
            controller = PlantSession(
                private, directory.name, plan(), public_roots=(public, directory)
            )
            metadata = directory / "run.json"
            metadata.write_text(
                json.dumps(
                    json.loads(metadata.read_text())
                    | {"draft_intervention": controller.fingerprint}
                )
            )
            chunks = directory / "final_chunks.jsonl"
            outputs = [json.loads(line) for line in chunks.read_text().splitlines()]
            exposed = controller.apply(1, 0, "executor", output())
            outputs[0]["sentences"][0] = exposed.sentences[0].model_dump()
            chunks.write_text("".join(json.dumps(row) + "\n" for row in outputs))
            bindings.extend(
                ["--planted-episode-run", str(public), str(directory), str(private)]
            )
        runs.append(prepare(public, directory, private_plants=private))

    labels = tmp_path / "assessments.jsonl"
    labels.write_text(
        "".join(
            row.model_copy(update={"correct": bool(i % 2)}).model_dump_json() + "\n"
            for i, data in enumerate(runs)
            for row in records(data, panel())
        )
    )
    config, settings = tmp_path / "panel.json", tmp_path / "policy.json"
    config.write_text(panel().model_dump_json())
    settings.write_text(policy().model_dump_json())
    shared = [
        "--panel",
        str(config),
        "--policy",
        str(settings),
        "--assessments",
        str(labels),
    ]
    monkeypatch.setattr("sys.argv", ["calibration", *bindings, *shared])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["categories"]["source_fidelity"]["author_pairable_units"] == 3
    assert result["diagnostic_pass"] and not result["pilot_readiness_certified"]

    bindings[bindings.index(str(private_a))] = str(private_b)
    monkeypatch.setattr("sys.argv", ["calibration", *bindings, *shared])
    with pytest.raises(
        ValueError, match="private plant binding belongs to another run"
    ):
        main()


@pytest.mark.parametrize("author_units,passes", [(0, False), (1, False), (2, True)])
def test_pooled_calibration_requires_policy_minimum_author_judge_overlap(
    tmp_path, author_units, passes
):
    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / f"run-{i}", public)) for i in range(4)]
    labels = []
    for i, data in enumerate(inputs):
        for row in records(data, panel()):
            if row.assessor == "human" and i >= author_units:
                continue
            labels.append(row.model_copy(update={"correct": bool(i % 2)}))
    settings = policy().model_copy(
        update={"author_rule": "pooled", "maximum_unknown_fraction": 0.5}
    )
    report = calibrate(inputs, panel(), labels, settings)
    assert report["diagnostic_pass"] == passes
    source = report["categories"]["source_fidelity"]
    assert source["among_judges"]["value"] == 1
    assert source["pooled_with_author"]["value"] == 1
    assert source["author_pairable_units"] == author_units
    assert source["author_reference_sufficient"] == passes
    assert not report["pilot_readiness_certified"]


def test_pooled_calibration_does_not_count_nonoverlapping_author_labels_as_reference(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / f"run-{i}", public)) for i in range(4)]
    labels = []
    for i, data in enumerate(inputs):
        for row in records(data, panel()):
            if (row.assessor == "human") != (i >= 2):
                continue
            labels.append(row.model_copy(update={"correct": bool(i % 2)}))
    report = calibrate(
        inputs,
        panel(),
        labels,
        policy().model_copy(
            update={"author_rule": "pooled", "maximum_unknown_fraction": 1.0}
        ),
    )
    assert not report["diagnostic_pass"]
    source = report["categories"]["source_fidelity"]
    assert source["among_judges"]["value"] == source["pooled_with_author"]["value"] == 1
    assert source["author_pairable_units"] == 0


def test_pooled_calibration_cannot_borrow_author_support_from_another_category(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / f"run-{i}", public)) for i in range(4)]
    labels = []
    for i, data in enumerate(inputs):
        source_ids = {
            item.id for item in data.items if item.category == "source_fidelity"
        }
        for row in records(data, panel()):
            if row.assessor == "human" and row.item_id in source_ids:
                continue
            labels.append(row.model_copy(update={"correct": bool(i % 2)}))
    settings = policy().model_copy(
        update={
            "author_rule": "pooled",
            "maximum_unknown_fraction": 0.5,
            "categories": ["source_fidelity", "client_preference"],
        }
    )
    report = calibrate(inputs, panel(), labels, settings)
    assert not report["diagnostic_pass"]
    source = report["categories"]["source_fidelity"]
    preference = report["categories"]["client_preference"]
    assert source["author_pairable_units"] == 0 and not source["diagnostic_pass"]
    assert preference["author_pairable_units"] == 4 and preference["diagnostic_pass"]
