import math
import random

import pytest

from analysis.paired import (
    RunScore,
    episode_differences,
    holm,
    paired_bootstrap,
    paired_wilcoxon,
    primary_family,
)


def test_three_replicates_are_averaged_before_efforts_and_episode_inference():
    rows = [
        RunScore(
            episode=f"E{episode}",
            condition=condition,
            replicate=replicate,
            score=value + replicate / 100,
        )
        for episode in range(12)
        for condition, value in (
            ("soc-low", 0.8),
            ("soc-high", 0.9),
            ("rag-low", 0.6),
            ("rag-high", 0.7),
        )
        for replicate in range(3)
    ]
    differences = episode_differences(
        rows, left=["soc-low", "soc-high"], right=["rag-low", "rag-high"]
    )
    assert len(differences) == 12 and all(
        value == pytest.approx(0.2) for value in differences.values()
    )
    for invalid in (
        rows + rows[:1],
        rows[:-1],
        rows + [RunScore(episode="E13", condition="soc-low", replicate=0, score=0.5)],
    ):
        with pytest.raises(ValueError):
            episode_differences(
                invalid, left=["soc-low", "soc-high"], right=["rag-low", "rag-high"]
            )
    with pytest.raises(ValueError):
        episode_differences(rows, left=["soc-low"], right=["soc-low"])


def test_signed_rank_handles_ties_zeros_and_label_swap_without_approximations():
    assert paired_wilcoxon([1, 2, 3])["pvalue"] == 0.25
    assert paired_wilcoxon([1, 1, 0, 0])["pvalue"] == 0.5
    assert paired_wilcoxon([0, 0])["pvalue"] == 1
    values = [0.2, -0.1, 0.3, 0, 0.1, -0.2, 0.5, 0.4, 0.3, 0.15, 0.3, -0.05]
    assert (
        paired_wilcoxon(values)["pvalue"]
        == paired_wilcoxon([-v for v in values])["pvalue"]
    )
    # Preserve the same non-inferiority hypothesis by transforming direction AND margin.
    before = paired_wilcoxon(values, alternative="greater", null_shift=0.05)
    after = paired_wilcoxon([-v for v in values], alternative="less", null_shift=-0.05)
    assert before["pvalue"] == after["pvalue"]
    for bad in ([1], [1] * 13, [1, math.nan]):
        with pytest.raises(ValueError):
            paired_wilcoxon(bad)


def test_bootstrap_resamples_episodes_is_seeded_and_flips_interval_sign():
    values = [float(v) / 20 for v in range(12)]
    one = paired_bootstrap(values, seed=117, samples=500)
    assert one == paired_bootstrap(values, seed=117, samples=500)
    swapped = paired_bootstrap([-v for v in values], seed=117, samples=500)
    assert swapped["low"] == pytest.approx(-one["high"])
    assert swapped["high"] == pytest.approx(-one["low"])
    with pytest.raises(ValueError):
        paired_bootstrap(values, seed=1, samples=0)


def test_holm_matches_statsmodels_and_requires_the_three_primary_tests():
    from statsmodels.stats.multitest import multipletests

    rng = random.Random(52)
    for _ in range(25):
        ps = [rng.random() / 10 for _ in range(3)]
        assert holm(ps) == pytest.approx(multipletests(ps, method="holm")[1])
    assert primary_family({"form": 0.01, "keep": 0.04, "align": 0.02}) == pytest.approx(
        {"form": 0.03, "keep": 0.04, "align": 0.04}
    )
    for invalid in ([], [-0.1], [math.nan], [1.1]):
        with pytest.raises(ValueError):
            holm(invalid)
    with pytest.raises(ValueError):
        primary_family({"form": 0.01, "keep": 0.02})


def test_nominal_alpha_matches_independent_krippendorff_package_with_missingness():
    import krippendorff
    import numpy as np

    from eval.calibration import nominal_alpha

    rng = random.Random(581)
    for _ in range(20):
        units = [[rng.choice([True, False, None]) for _ in range(4)] for _ in range(20)]
        external = np.array(
            [
                [np.nan if value is None else int(value) for value in unit]
                for unit in units
            ],
            dtype=float,
        ).T
        assert nominal_alpha(units).value == pytest.approx(
            krippendorff.alpha(
                reliability_data=external, level_of_measurement="nominal"
            )
        )


def test_fixed_seed_2000_study_validation_reports_raw_and_corrected_power():
    from analysis.validation import simulate

    report = simulate(seed=20261203)
    assert report["studies"] == 2000 and report["episodes"] == 12
    assert report["null_within_1_5_points"]
    assert 0.70 < report["power_unadjusted"] < 0.85
    assert report["holm_focal_power"] <= report["power_unadjusted"]
    assert report["holm_familywise_null_rate"] <= 0.065
    with pytest.raises(ValueError):
        simulate(seed=1, units=13)
    with pytest.raises(ValueError):
        simulate(seed=1, studies=1999)


def test_paired_cli_preserves_episode_unit_and_explicit_margin(
    tmp_path, monkeypatch, capsys
):
    import json

    from analysis.paired import main

    rows = [
        RunScore(episode=f"E{i}", condition=condition, replicate=replicate, score=value)
        for i in range(3)
        for condition, value in (("candidate", 0.85), ("principal", 0.8))
        for replicate in range(3)
    ]
    source = tmp_path / "scores.json"
    source.write_text(json.dumps([row.model_dump() for row in rows]))
    monkeypatch.setattr(
        "sys.argv",
        [
            "paired",
            str(source),
            "--left",
            "candidate",
            "--right",
            "principal",
            "--seed",
            "51",
            "--samples",
            "100",
            "--alternative",
            "greater",
            "--null-shift",
            "0.05",
        ],
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["test"]["episodes"] == 3
    assert result["test"]["null_shift"] == 0.05
    assert result["interval"]["mean_difference"] == pytest.approx(0.05)
    for left, right in (
        ([], ["principal"]),
        (["candidate", "candidate"], ["principal"]),
    ):
        with pytest.raises(ValueError):
            episode_differences(rows, left=left, right=right)
    with pytest.raises(ValueError):
        episode_differences(rows, left=["candidate"], right=["other"])
    with pytest.raises(ValueError):
        paired_wilcoxon([0.1, 0.2], null_shift=math.inf)


def test_simulation_cli_is_reproducible(tmp_path, monkeypatch, capsys):
    import json

    from analysis.validation import main

    monkeypatch.setattr("sys.argv", ["validation", "--seed", "20261203"])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["null_rejection_rate"] == 0.039
    assert report["power_unadjusted"] == 0.7575
