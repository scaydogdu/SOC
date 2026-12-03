"""Fixed-seed synthetic paired-test checks; not study evidence or a power guarantee."""

import argparse
import json
import math

from analysis.paired import holm


def simulate(
    *,
    seed: int,
    studies: int = 2000,
    units: int = 12,
    effect: float = 0.9,
    alpha: float = 0.05,
) -> dict[str, object]:
    import numpy as np
    from scipy.stats import wilcoxon

    if (
        studies < 2000
        or not 2 <= units <= 12
        or not math.isfinite(effect)
        or effect <= 0
        or not 0 < alpha < 1
    ):
        raise ValueError(
            "simulation requires at least 2000 studies, 2..12 units and finite positive effect/valid alpha"
        )
    rng = np.random.default_rng(seed)
    null = rng.normal(size=(studies, units))
    alternative = rng.normal(effect, 1, size=(studies, units))
    # Continuous normal draws have no exact ties/zeros; the exact rank distribution
    # agrees with the exhaustive permutation path used for actual paired data.
    null_p = wilcoxon(null, axis=1, method="exact").pvalue
    power_p = wilcoxon(alternative, axis=1, method="exact").pvalue
    family = rng.normal(size=(studies, 3, units))
    family_p = wilcoxon(family, axis=2, method="exact").pvalue
    adjusted_null = sum(min(holm(row.tolist())) <= alpha for row in family_p) / studies
    focal_family = family_p.copy()
    focal_family[:, 0] = power_p
    adjusted_power = (
        sum(holm(row.tolist())[0] <= alpha for row in focal_family) / studies
    )
    rate = float(np.mean(null_p <= alpha))
    return {
        "seed": seed,
        "studies": studies,
        "episodes": units,
        "effect": effect,
        "alpha": alpha,
        "null_rejection_rate": rate,
        "null_within_1_5_points": abs(rate - alpha) <= 0.015,
        "power_unadjusted": float(np.mean(power_p <= alpha)),
        "holm_familywise_null_rate": adjusted_null,
        "holm_focal_power": adjusted_power,
        "scope": "synthetic independent normal differences; no real outcome calibration",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--studies", type=int, default=2000)
    args = parser.parse_args()
    print(json.dumps(simulate(seed=args.seed, studies=args.studies), indent=2))


if __name__ == "__main__":
    main()
