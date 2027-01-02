"""Require that the shards ran every collected test exactly once.

    python3 scripts/ci/check_unit_shards.py FOLDER FOLDER

Each folder holds the lists that `unit_shard.py` wrote for one shard.
"""

import collections
import pathlib
import sys


def _tests(path: pathlib.Path) -> collections.Counter[str]:
    return collections.Counter(path.read_text(encoding="utf-8").splitlines())


def _problem(folders: list[pathlib.Path]) -> str:
    collected = [_tests(folder / "collected.txt") for folder in folders]
    if not collected or not collected[0]:
        return "No tests were collected."
    if any(other != collected[0] for other in collected[1:]):
        return "The shards collected different tests."
    ran: collections.Counter[str] = collections.Counter()
    for folder in folders:
        ran += _tests(folder / "selected.txt")
    neither = (collected[0] - ran).total()
    repeated = (ran - collected[0]).total()
    if neither or repeated:
        return f"{neither} in neither shard, {repeated} run more than once."
    return ""


def main() -> int:
    """Compare the lists in the folders named on the command line.

    Returns:
        Zero when every test ran exactly once, one otherwise.
    """
    try:
        problem = _problem([pathlib.Path(name) for name in sys.argv[1:]])
    except OSError as error:
        problem = f"Cannot read the lists of a shard: {error}"
    if problem:
        print(problem, file=sys.stderr)
        print(
            "Rerun all jobs. If it fails again, compare hashed test IDs.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
