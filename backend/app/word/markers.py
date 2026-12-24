"""Finds `{{name}}` in the text of one paragraph."""

import bisect
from collections.abc import Iterator, Sequence
import dataclasses
import itertools
import re

from lxml import etree

from app import api_models
from app.word import markup
from app.word import names
from app.word import notices
from app.word import places

_MARKER = re.compile(r"(?<!\{)\{\{([^{}\t\n]*)\}\}(?!\})")
# Text that a marker's name cannot contain.
_BREAKS = {
    f"{markup.WORD}tab": "\t",
    f"{markup.WORD}br": "\n",
    f"{markup.WORD}cr": "\n",
}
# Characters that Word saves as elements and a name can contain.
_CHARACTERS = {f"{markup.WORD}noBreakHyphen": "-"}


@dataclasses.dataclass(frozen=True, slots=True)
class _Run:
    """A piece of a paragraph's text."""

    position: int
    element: etree._Element
    text: str
    fixed: bool


def _markers(runs: Sequence[_Run]) -> Iterator[places.Place | places.Skipped]:
    joined = "".join(run.text for run in runs)
    starts = list(
        itertools.accumulate((len(run.text) for run in runs), initial=0)
    )
    texts = [run.element for run in runs]
    rest: list[str] = []
    end = 0
    for match in _MARKER.finditer(joined):
        name = names._valid_name(match[1])
        if not names._key(name):
            continue
        rest.append(joined[end : match.start()])
        end = match.end()
        index = bisect.bisect_right(starts, match.start()) - 1
        last = bisect.bisect_left(starts, match.end())
        if any(run.fixed for run in runs[index:last]):
            yield places.Skipped(api_models.NoticeCode.LOCKED_CONTENT, name)
            continue
        yield places.Place(
            key=f"name:{names._key(name)}",
            kind=places.Kind.TEXT,
            label=names._label(name),
            element=texts[index],
            texts=texts,
            span=match.span(),
            position=runs[index].position,
        )
    rest.append(joined[end:])
    # A separator keeps braces on both sides of a marker apart.
    left = "\x00".join(rest)
    found = [index for mark in ("{{", "}}") if (index := left.find(mark)) >= 0]
    if found:
        start = max(0, min(found) - 20)
        yield places.Skipped(
            api_models.NoticeCode.MALFORMED_MARKER,
            left[start : start + notices._QUOTE_LENGTH].replace("\x00", " "),
        )
