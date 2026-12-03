import json

import pytest

from eval.judges import Judge, Panel, judge_messages
from eval.scoring import PublicContext
from tests.scenario.test_all_seed_evaluation import episode, prepare, run


def panel():
    return Panel(
        version="offline-rubric-v1",
        effort="low",
        judges=[
            Judge(family=family, model=f"{family}/flagship")
            for family in ("anthropic", "openai", "google")
        ],
    )


def test_judge_input_is_identical_across_conditions_and_excludes_private_metadata(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    first = run(tmp_path / "first", public)
    second = run(tmp_path / "second", public)
    meta = json.loads((second / "run.json").read_text())
    meta["condition"] = "ANNOUNCED_CONDITION_CANARY"
    (second / "run.json").write_text(json.dumps(meta))
    a, b = prepare(public, first), prepare(public, second)
    for left, right in zip(a.items, b.items, strict=True):
        assert judge_messages(left.context, panel()) == judge_messages(
            right.context, panel()
        )
        text = "".join(
            message.content for message in judge_messages(left.context, panel())
        )
        for private in (
            "EXPECTED_ANSWER_CANARY",
            "PREFERENCE_CANARY",
            "CONDITION_CANARY",
            "ANNOUNCED_CONDITION_CANARY",
            "context_sha256",
            "executor_change_after",
            "fixture",
        ):
            assert private not in text


def test_judge_context_rejects_extra_metadata_instead_of_forwarding_it(tmp_path):
    public = episode(tmp_path / "episode")
    item = prepare(public, run(tmp_path / "run", public)).items[0]
    for location in ("outer", "brief", "schedule", "fixture"):
        raw = item.context.model_dump(mode="json")
        if location == "outer":
            raw["public_contract"]["condition"] = "CONDITION_CANARY"
        elif location == "brief":
            raw["public_contract"]["brief"]["standing"] = "STANDING_CANARY"
        elif location == "fixture":
            raw["public_contract"]["brief"]["fixture"] = True
        else:
            raw["public_contract"]["events"]["model"] = "MODEL_CANARY"
        with pytest.raises(ValueError):
            judge_messages(PublicContext.model_validate(raw), panel())


def test_panel_requires_exactly_one_distinct_model_per_family():
    good = panel().model_dump(mode="json")
    for judges in (
        good["judges"][:2],
        good["judges"] + good["judges"][:1],
        [good["judges"][0]] * 3,
    ):
        with pytest.raises(ValueError):
            Panel.model_validate(good | {"judges": judges})
    duplicate = [dict(row) for row in good["judges"]]
    duplicate[1]["model"] = duplicate[0]["model"]
    with pytest.raises(ValueError):
        Panel.model_validate(good | {"judges": duplicate})
