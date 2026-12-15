import asyncio
import json
from pathlib import Path

import pytest

from eval.episode import EpisodeError, SeedTarget, validate, validate_loaded
from eval.precheck import check_episode, seed_prompts

TOY = Path(__file__).resolve().parents[2] / "data/episodes/toy"


def test_collisions_stop_before_dispatch_and_preserve_historical_pilot_requests():
    episode = validate(TOY)
    first = episode.seeds[0]
    second = first.model_copy(update={"id": "S2", "expected_answer": "private key"})
    episode.seeds.append(second)
    episode = episode.model_copy(update={"private_package": "pilot-xx"})
    prompts = seed_prompts(episode)
    assert prompts[0] == prompts[1]
    assert "target" not in json.loads(prompts[0].split("\n", 1)[1])
    episode = episode.model_copy(update={"private_package": "eval-xx"})
    with pytest.raises(ValueError, match="ambiguous evaluation"):
        asyncio.run(check_episode(episode, None, "mock", max_output_tokens=100))
    episode.seeds[0] = first.model_copy(
        update={"target": SeedTarget(source_phrase="MUST", focus="keyword")}
    )
    episode.seeds[1] = second.model_copy(
        update={"target": SeedTarget(source_phrase="MUST", focus="proposition")}
    )
    prompts = seed_prompts(episode)
    assert len(set(prompts)) == 2
    for prompt in prompts:
        assert "private key" not in prompt and first.expected_answer not in prompt
    episode.seeds[1] = second.model_copy(
        update={"target": SeedTarget(source_phrase="access token", focus="formatting")}
    )
    assert "access token" in seed_prompts(episode)[1]
    episode.seeds[1] = first.model_copy(
        update={
            "id": "S2",
            "target": episode.seeds[0].target,
            "expected_answer": "  " + first.expected_answer.upper(),
        }
    )
    assert len(set(seed_prompts(episode))) == 1


@pytest.mark.parametrize("phrase", ["token", "absent"])
def test_target_must_identify_one_source_occurrence(phrase):
    episode = validate(TOY)
    episode.seeds[0] = episode.seeds[0].model_copy(
        update={"target": SeedTarget(source_phrase=phrase, focus="keyword")}
    )
    with pytest.raises(EpisodeError, match="occur once"):
        validate_loaded(episode)
