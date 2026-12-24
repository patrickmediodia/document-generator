"""Follows every way Word can read one story, all at once.

A story is content in which every field begins and ends: a body, a header, a
text box. Each tracked change can be accepted or rejected, so there are many
ways to read one. This keeps each distinct state a reader can be in, whichever
way it came there, and refuses the story if any of them is not allowed.
"""

from collections.abc import Callable, Iterable

from app import errors
from app.word.rules import field_codes
from app.word.rules import refusals

# More states at once than this are refused.
MAX_STATES = 64
# Word nests fields no deeper than this.
MAX_OPEN_FIELDS = 20

# The open fields, outermost first.
type _State = tuple[field_codes.Field, ...]


def _is_in_code(states: set[_State]) -> bool:
    return any(state and state[-1] != field_codes.RESULT for state in states)


def _require(holds: bool) -> None:
    """Refuses a field that Word would not have written this way.

    Raises:
        errors.RefusedError: The condition does not hold.
    """
    if not holds:
        raise errors.RefusedError(*refusals.FIELD)


def _begin(state: _State) -> _State:
    _require(len(state) < MAX_OPEN_FIELDS)
    if state:
        state = (*state[:-1], field_codes.nest(state[-1]))
    return (*state, field_codes.Field())


def _separate(state: _State) -> _State:
    _require(bool(state))
    field_codes.end_instruction(state[-1])
    return (*state[:-1], field_codes.RESULT)


def _end(state: _State) -> _State:
    _require(bool(state))
    field_codes.end_instruction(state[-1])
    return state[:-1]


def _code(state: _State, text: str) -> _State:
    # Instruction text stands only in a field, before its result.
    _require(bool(state) and state[-1] != field_codes.RESULT)
    return (*state[:-1], field_codes.read(state[-1], text))


def _space(state: _State) -> _State:
    if not state or state[-1] == field_codes.RESULT:
        return state
    return (*state[:-1], field_codes.read(state[-1], " "))


def _text(state: _State) -> _State:
    # Ordinary text could become part of the code of the field around it.
    _require(not state or state[-1] == field_codes.RESULT)
    return state


class Reading:
    """The states that one story can have been read into."""

    def __init__(self) -> None:
        """Starts with no field open."""
        self._states: set[_State] = {()}
        # The last states asked about, and whether one of them was in a code.
        # A set of states is replaced, never changed.
        self._asked: tuple[set[_State], bool] = (self._states, False)
        # Each change being read, with the states from before it.
        self._open: list[tuple[object, set[_State]]] = []

    def enter(self, changes: tuple[object, ...]) -> None:
        """Moves to content inside the given changes, outermost first.

        A change that is left behind can have been rejected or accepted, so the
        states from with and without its content are joined. Content next to
        content of the same change is kept or dropped together with it.
        """
        if not changes and not self._open:
            return
        kept = self._shared(changes)
        while len(self._open) > kept:
            self._join(self._open.pop()[1])
        self._open.extend((change, self._states) for change in changes[kept:])

    def _shared(self, changes: tuple[object, ...]) -> int:
        """Counts the open changes that are also around the given content.

        Returns:
            How many, from the outermost.
        """
        kept = 0
        for change, (other, _) in zip(changes, self._open, strict=False):
            if change != other:
                break
            kept += 1
        return kept

    def in_code(self, changes: tuple[object, ...]) -> bool:
        """Checks whether content here can be part of a field's code.

        Args:
            changes: The changes around the content, outermost first.

        Returns:
            True if a reader who sees it can be between the start of a field
            and its separator or end.
        """
        if self._asked[0] is not self._states:
            self._asked = (self._states, _is_in_code(self._states))
        if not self._open:
            return self._asked[1]
        # The states from before a change that is over also reach this far.
        over = self._open[self._shared(changes) :]
        return self._asked[1] or any(_is_in_code(before) for _, before in over)

    def _join(self, others: set[_State]) -> None:
        """Adds other states a reader can be in.

        Raises:
            errors.RefusedError: There are too many to follow.
        """
        self._states = self._states | others
        if len(self._states) > MAX_STATES:
            raise errors.RefusedError(*refusals.TOO_MANY_CHANGES)

    def fork(self, ways: Iterable[Callable[[], None]]) -> None:
        """Reads each of several alternatives from where the story stands.

        Args:
            ways: Each reads one alternative into this object.
        """
        before = self._states
        after: list[set[_State]] = []
        for way in ways:
            self._states = before
            way()
            after.append(self._states)
        self._states = set()
        for states in after:
            self._join(states)

    def _step(self, step: Callable[[_State], _State]) -> None:
        self._states = {step(state) for state in self._states}

    def begin(self) -> None:
        """Reads the start of a field."""
        self._step(_begin)

    def separate(self) -> None:
        """Reads the separator between an instruction and its result."""
        self._step(_separate)

    def end(self) -> None:
        """Reads the end of a field."""
        self._step(_end)

    def code(self, text: str) -> None:
        """Reads instruction text."""
        self._step(lambda state: _code(state, text))

    def space(self) -> None:
        """Reads what parts two words: a space, tab or break."""
        self._step(_space)

    def text(self) -> None:
        """Reads ordinary text or a symbol."""
        self._step(_text)

    def close(self) -> None:
        """Ends the story.

        Raises:
            errors.RefusedError: A field can be left open.
        """
        self.enter(())
        _require(self._states == {()})
