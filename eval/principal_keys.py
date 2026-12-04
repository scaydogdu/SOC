"""Export only authored principal preferences/aliases to an isolated private key."""

import argparse
import os
from pathlib import Path

from eval.episode import validate
from soc.principal.simulator import AnswerKey, PreferenceAnswer, PrincipalSimulator
from soc.providers.client import configured_credentials, ensure_no_credentials


def export_key(episode_dir: Path, destination: Path) -> AnswerKey:
    if destination.resolve().is_relative_to(episode_dir.resolve()):
        raise ValueError("principal key must be outside the frozen episode directory")
    episode = validate(episode_dir)
    preferences = []
    for row in episode.hidden.preferences:
        if row.question_aliases is None:
            raise ValueError(f"preference {row.id} needs two or three authored aliases")
        preferences.append(
            PreferenceAnswer(
                id=row.id, answer=row.text, question_aliases=row.question_aliases
            )
        )
    key = AnswerKey(preferences=preferences)
    # Same normalization/collision check as runtime, with no cache creation or
    # access to seeds, expected answers, provider routes or fallback callbacks.
    PrincipalSimulator.validate_key(key)
    raw = key.model_dump_json()
    ensure_no_credentials(configured_credentials(), raw)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as target:
        target.write(raw + "\n")
    return key


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    key = export_key(args.episode, args.output)
    print(
        f"Exported {len(key.preferences)} principal preferences; private values omitted."
    )


if __name__ == "__main__":
    main()
