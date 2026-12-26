"""An event loop for tests of what depends on waiting."""

import asyncio
import selectors
from typing import override


class Loop(asyncio.SelectorEventLoop):
    """An event loop whose time passes only when a test says."""

    def __init__(self) -> None:
        """Starts at time zero."""
        super().__init__(selectors.DefaultSelector())
        self.now = 0.0

    @override
    def time(self) -> float:
        return self.now
