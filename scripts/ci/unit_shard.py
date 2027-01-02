"""Run one shard of the tests, and list which they were."""

import hashlib
import pathlib
import re

import pytest


def _digest(item: pytest.Item) -> str:
    return hashlib.sha256(item.nodeid.encode()).hexdigest()


def _shard(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"([1-9])/([1-9])", value)
    if match is None or int(match[1]) > int(match[2]):
        raise pytest.UsageError("--shard takes a part and a total, as 1/2")
    return int(match[1]), int(match[2])


def _is_first_worker(config: pytest.Config) -> bool:
    worker: object = getattr(config, "workerinput", {"workerid": "gw0"})
    return isinstance(worker, dict) and worker["workerid"] == "gw0"


def _write(config: pytest.Config, name: str, items: list[pytest.Item]) -> None:
    if not _is_first_worker(config):
        return
    folder = pathlib.Path(config.getoption("shard_lists"))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(
        "".join(f"{_digest(item)}\n" for item in items), encoding="utf-8"
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add the options of a shard."""
    parser.addoption("--shard", type=_shard, required=True)
    parser.addoption("--shard-lists", required=True)


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """List every test, then keep those of this shard."""
    _write(config, "collected.txt", items)
    part, total = config.getoption("shard")
    kept: list[pytest.Item] = []
    others: list[pytest.Item] = []
    for item in items:
        mine = int(_digest(item), 16) % total == part - 1
        (kept if mine else others).append(item)
    config.hook.pytest_deselected(items=others)
    items[:] = kept


def pytest_collection_finish(session: pytest.Session) -> None:
    """List the tests that will run, after every other selection."""
    _write(session.config, "selected.txt", session.items)
