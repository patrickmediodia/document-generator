"""Tests which part each relationship's target names."""

import posixpath
import urllib.parse

import hypothesis
from hypothesis import strategies as st

from app.word.package import parts

_FOLDERS = ("word", "a", "_rels", "\u00e9 b")
_STEPS = (
    *("..", ".", "", "a", "B", "x.png", "a b", "a..", "..b", "&", "\u00c9"),
    *("%2e%2e", "%2F", "..\n", ".\n"),
)


def _whole(source: str, target: str, *, decoded: bool) -> str:
    """Normalizes the path to the folder and the target as one.

    Returns:
        The name, which takes long to work out under a long folder.
    """
    written = urllib.parse.unquote(target) if decoded else target
    folder = posixpath.join("/", posixpath.dirname(source))
    joined = posixpath.join(folder, posixpath.normpath(written).lower())
    return posixpath.normpath(joined).lstrip("/").lower()


_SOURCES = st.lists(st.sampled_from(_FOLDERS), max_size=4).map(
    lambda folders: "/".join([*folders, "p.xml"])
)
_TARGETS = st.builds(
    lambda start, steps: start + "/".join(steps),
    st.sampled_from(["", "/", "//", "///"]),
    st.lists(st.sampled_from(_STEPS), max_size=6),
)


@hypothesis.settings(max_examples=5000, derandomize=True, deadline=None)
@hypothesis.given(source=_SOURCES, target=_TARGETS, decoded=st.booleans())
def test_names_what_normalizing_the_whole_path_names(
    source: str, target: str, *, decoded: bool
) -> None:
    """Checks many made-up names, among them ones that leave their folder."""
    names = list(parts.linked_names(source, [target], decoded=decoded))

    assert names == [_whole(source, target, decoded=decoded)]
