"""Selects a single interval of a pinned PDF under RFC 9110."""

import re

from starlette import datastructures


def _position(value: str) -> int:
    # Nine significant digits exceed any stored PDF. Avoid the integer
    # conversion limit even for a range of thousands of digits.
    return int(value.lstrip("0")[:9] or "0")


def select(
    headers: datastructures.Headers, tag: str, size: int
) -> range | None:
    """Chooses a single interval, falling back to the full file.

    Returns:
        A range (empty if unsatisfiable), or None for a full response.
    """
    values = headers.getlist("range")
    if len(values) != 1 or headers.getlist("if-range") not in ([], [tag]):
        return None
    match = re.fullmatch(r"(?i:bytes)=([0-9]*)-([0-9]*)", values[0])
    if not match:
        return None
    first, last = match.groups()
    if not first:
        return range(max(0, size - _position(last)), size) if last else None
    start = _position(first)
    if last:
        left, right = first.lstrip("0"), last.lstrip("0")
        if (len(left), left) > (len(right), right):
            return None
    return range(start, min(size, _position(last) + 1) if last else size)
