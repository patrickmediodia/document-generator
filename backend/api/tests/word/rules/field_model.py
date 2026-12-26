"""Runs the built Lean model and asks it about documents."""

import subprocess
import types
from typing import Self


class Model:
    """One running model, which judges a document for each line it is sent."""

    def __init__(self, program: str) -> None:
        """Starts the program.

        Args:
            program: The path of the built model.
        """
        self._process = subprocess.Popen(
            [program],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

    def __enter__(self) -> Self:
        """Returns the running model."""
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: types.TracebackType | None,
    ) -> None:
        """Ends the program."""
        self._process.communicate()

    def accepts(self, line: str) -> bool:
        """Asks about one document.

        Args:
            line: The document in the model's form.

        Returns:
            True if every version of it is safe.
        """
        assert self._process.stdin is not None
        assert self._process.stdout is not None
        self._process.stdin.write(line + "\n")
        self._process.stdin.flush()
        answer = self._process.stdout.readline().strip()
        assert answer in ("accepted", "refused"), (answer, line)
        return answer == "accepted"
