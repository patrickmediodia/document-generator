"""Runs the backup commands on a test library and looks into its copies."""

import pathlib
import typing

import bins
import pytest
import stores

from app.backup import __main__ as command_line


class Ran(typing.NamedTuple):
    """How one command ended.

    Attributes:
        code: The exit code.
        output: What it printed, errors included.
    """

    code: int
    output: str


class Folders(typing.NamedTuple):
    """A library and the folder that its copies go to.

    Attributes:
        data: The data directory.
        backup: The backup folder.
    """

    data: pathlib.Path
    backup: pathlib.Path

    def run(self, *arguments: str) -> Ran:
        """Runs one command as the command line would.

        Returns:
            How it ended.
        """
        printed: list[str] = []
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DOCGEN_DATA_DIR", str(self.data))
            patch.setenv("DOCGEN_BACKUP_DIR", str(self.backup))
            code = command_line.main(list(arguments), printed.append)
        return Ran(code, "\n".join(printed))

    def save(self) -> str:
        """Saves a copy, which must work.

        Returns:
            The copy's name.
        """
        ran = self.run("save")
        assert ran.code == 0, ran.output
        return self.copies()[-1]

    def copies(self) -> list[str]:
        """Lists the names of the copies, oldest first.

        Returns:
            The names.
        """
        found = (self.backup / "copies").glob("*.sqlite3")
        return sorted(path.stem for path in found)


def add(directory: pathlib.Path, *files: bytes) -> None:
    """Adds a template for each content, starting the library if needed."""
    store = stores.store(directory)
    store.prepare()
    for number, content in enumerate(files):
        store.add(stores.template(content, f"Template {number}"), content)


def delete_all(directory: pathlib.Path) -> None:
    """Deletes every template of a library."""
    store = stores.store(directory)
    for summary in store.summaries():
        bins.remove(store, summary.id)


def contents(directory: pathlib.Path) -> set[bytes]:
    """Reads the file of every template of a library.

    Returns:
        The files.
    """
    store = stores.store(directory)
    found = set()
    for summary in store.summaries():
        content = store.content(summary.id)
        assert isinstance(content, bytes)
        found.add(content)
    return found
