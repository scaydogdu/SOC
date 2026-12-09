"""Reject tracked private episode data before tests, logs, or publication."""

import subprocess
import sys
from pathlib import Path

from eval.private import private_name

TOY = Path("data/episodes/toy")


def leaks(paths: list[str]) -> list[str]:
    return sorted(
        path
        for path in paths
        if private_name(Path(path).name) and not Path(path).is_relative_to(TOY)
    )


def main() -> int:
    result = subprocess.run(
        ["git", "ls-files", "-z"], check=True, stdout=subprocess.PIPE
    )
    found = leaks([p for p in result.stdout.decode().split("\0") if p])
    if found:
        print("Tracked private episode paths are forbidden:", file=sys.stderr)
        for path in found:
            print(path, file=sys.stderr)
        return 1
    print("Private-content leak check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
