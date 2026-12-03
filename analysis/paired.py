"""Episode-level paired statistical primitives, not a frozen outcome specification.

Three replicates are averaged per condition, then configured condition groups are
averaged equally. All inference and resampling use at most twelve episode pairs.
"""

import argparse
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import fmean
from typing import Literal

from pydantic import Field

from soc.episode import NonBlank, Record


class RunScore(Record):
    episode: NonBlank
    condition: NonBlank
    replicate: Literal[0, 1, 2]
    score: float = Field(ge=0, le=1, allow_inf_nan=False)


def episode_differences(
    rows: Sequence[RunScore], *, left: Sequence[str], right: Sequence[str]
) -> dict[str, float]:
    if (
        not left
        or not right
        or set(left) & set(right)
        or len(set(left)) != len(left)
        or len(set(right)) != len(right)
    ):
        raise ValueError(
            "contrast requires distinct nonempty disjoint condition groups"
        )
    conditions = {*left, *right}
    cells: dict[tuple[str, str], dict[int, float]] = {}
    for row in rows:
        if row.condition not in conditions:
            raise ValueError("score names a condition outside the explicit contrast")
        cell = cells.setdefault((row.episode, row.condition), {})
        if row.replicate in cell:
            raise ValueError("duplicate episode/condition/replicate")
        cell[row.replicate] = row.score
    episodes = sorted({row.episode for row in rows})
    if not 2 <= len(episodes) <= 12:
        raise ValueError("paired inference requires 2 to 12 episode units")
    if any(
        set(cells.get((episode, condition), {})) != {0, 1, 2}
        for episode in episodes
        for condition in conditions
    ):
        raise ValueError("each episode and condition requires exactly three replicates")
    means = {key: fmean(values.values()) for key, values in cells.items()}
    return {
        episode: fmean(means[episode, condition] for condition in left)
        - fmean(means[episode, condition] for condition in right)
        for episode in episodes
    }


def _values(values: Sequence[float]) -> list[float]:
    if not 2 <= len(values) <= 12 or not all(math.isfinite(value) for value in values):
        raise ValueError("paired values require 2 to 12 finite episode differences")
    return list(values)


def paired_wilcoxon(
    differences: Sequence[float],
    *,
    alternative: Literal["two-sided", "greater", "less"] = "two-sided",
    null_shift: float = 0,
) -> dict[str, float | int | str]:
    from scipy.stats import PermutationMethod, wilcoxon

    values = _values(differences)
    if not math.isfinite(null_shift):
        raise ValueError("null shift must be finite")
    shifted = [value + null_shift for value in values]
    if not any(shifted):
        statistic, pvalue = 0.0, 1.0
    else:
        # Exhaustive sign permutations handle ties/zeros without asymptotic claims.
        result = wilcoxon(
            shifted,
            alternative=alternative,
            zero_method="wilcox",
            method=PermutationMethod(n_resamples=math.inf),
        )
        statistic, pvalue = float(result.statistic), float(result.pvalue)
    return {
        "episodes": len(values),
        "mean_difference": fmean(values),
        "null_shift": null_shift,
        "alternative": alternative,
        "statistic": statistic,
        "pvalue": pvalue,
        "method": "exhaustive-sign-permutation",
    }


def paired_bootstrap(
    differences: Sequence[float], *, seed: int, samples: int = 10000
) -> dict[str, float | int]:
    values = _values(differences)
    if samples < 1:
        raise ValueError("bootstrap sample count must be positive")
    rng = random.Random(seed)
    draws = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(samples))

    def percentile(p: float) -> float:
        position = (len(draws) - 1) * p
        low = int(position)
        fraction = position - low
        return (
            draws[low] * (1 - fraction) + draws[min(low + 1, len(draws) - 1)] * fraction
        )

    return {
        "episodes": len(values),
        "mean_difference": fmean(values),
        "low": percentile(0.025),
        "high": percentile(0.975),
        "samples": samples,
        "seed": seed,
    }


def holm(pvalues: Sequence[float]) -> list[float]:
    if not pvalues or any(
        not math.isfinite(value) or not 0 <= value <= 1 for value in pvalues
    ):
        raise ValueError("Holm requires nonempty finite probabilities")
    result = [0.0] * len(pvalues)
    previous = 0.0
    for rank, index in enumerate(
        sorted(range(len(pvalues)), key=lambda index: pvalues[index])
    ):
        previous = max(previous, min(1.0, (len(pvalues) - rank) * pvalues[index]))
        result[index] = previous
    return result


def primary_family(pvalues: Mapping[str, float]) -> dict[str, float]:
    names = ["form", "keep", "align"]
    if set(pvalues) != set(names):
        raise ValueError(
            "registered primary family requires exactly Form, Keep and Align"
        )
    return dict(zip(names, holm([pvalues[name] for name in names]), strict=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "scores", type=Path, help="JSON array of episode/condition/replicate/score"
    )
    parser.add_argument("--left", nargs="+", required=True)
    parser.add_argument("--right", nargs="+", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--samples", type=int, default=10000)
    parser.add_argument(
        "--alternative", choices=("two-sided", "greater", "less"), default="two-sided"
    )
    parser.add_argument("--null-shift", type=float, default=0)
    args = parser.parse_args()
    rows = [RunScore.model_validate(row) for row in json.loads(args.scores.read_text())]
    differences = episode_differences(rows, left=args.left, right=args.right)
    print(
        json.dumps(
            {
                "episode_differences": differences,
                "test": paired_wilcoxon(
                    list(differences.values()),
                    alternative=args.alternative,
                    null_shift=args.null_shift,
                ),
                "interval": paired_bootstrap(
                    list(differences.values()), seed=args.seed, samples=args.samples
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
