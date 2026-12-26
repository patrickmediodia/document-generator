"""Tests which addresses of an attached template are on a local drive."""

import string
import urllib.parse

import hypothesis
from hypothesis import strategies as st
import pytest

from app.word.rules import addresses


@pytest.mark.parametrize(
    "address",
    [
        "C:\\Templates\\Letter.dotx",
        "d:/a.dotx",
        "file:///C:/Users/a/Normal.dotm",
        "FILE:///c:\\Templates\\a.dotx",
        "file:///C:/My%20Templates/a.dotx",
        "file:///Users/a/Library/Normal.dotm",
        "file:///Volumes/Stick/a.dotx",
        "file:///Applications/Microsoft%20Word.app/a.dotx",
        "file:///Library/Application%20Support/a.dotx",
        "file:///home/a/a.dotx",
        "file:///root/a.dotx",
        "file:///run/media/a/Stick/a.dotx",
        "file:///data/Templates/a.dotx",
    ],
)
def test_accepts_a_path_on_a_drive(address: str) -> None:
    """Checks what Windows, macOS and Linux programs record."""
    assert addresses.is_local_template(address)


@pytest.mark.parametrize(
    "address",
    [
        "file:///GLOBALROOT/Device/Mup/server/share/x.dotm",
        "file:///globalroot\\Device\\Mup\\server\\share\\x.dotm",
        "file:///%47LOBALROOT/Device/Mup/server/share/x.dotm",
        "file:///./UNC/server/share/x.dotm",
        "file:///%2E/unc/server/share/x.dotm",
        "file:///.\\UNC\\server\\share\\x.dotm",
        "file:///?/UNC/server/share/x.dotm",
        "file:///%3F/UNC/server/share/x.dotm",
        "file:///??/UNC/server/share/x.dotm",
        "file:///UNC/server/share/x.dotm",
        "file:///Device/Mup/server/share/x.dotm",
        "file:///Users/../GLOBALROOT/Device/Mup/server/x.dotm",
        "file:///C:/../../UNC/server/share/x.dotm",
        "file:///Users/%2e%2e/.%20./UNC/server/x.dotm",
        "file:///Users\\..\\./UNC/server/x.dotm",
        "file:///Us\ters/a/x.dotm",
    ],
)
def test_refuses_a_device_path(address: str) -> None:
    """Checks ways to reach another computer that look like a folder."""
    assert not addresses.is_local_template(address)


_NAME = st.text(string.ascii_letters + string.digits + "._?$- ", min_size=1)
_SEPARATOR = st.sampled_from(["/", "\\", "%2F", "%5C", "%5c"])
_ROOTS = frozenset(
    (
        *("applications", "home", "library", "media", "mnt", "opt"),
        *("private", "root", "run", "data", "srv", "tmp", "users", "usr"),
        *("var", "volumes"),
    )
)


def _encoded(data: st.DataObject, text: str) -> str:
    """Writes some characters of a text as their codes.

    Returns:
        The text, with the same meaning in an address.
    """
    return "".join(
        f"%{ord(c):02X}"
        if c not in ":/\\%" and data.draw(st.booleans(), label="encode")
        else c
        for c in text
    )


@hypothesis.given(
    first=_NAME.filter(lambda name: name.lower() not in _ROOTS),
    rest=st.lists(_NAME, min_size=1, max_size=4),
    separator=_SEPARATOR,
    data=st.data(),
)
def test_refuses_every_folder_that_no_system_has(
    first: str, rest: list[str], separator: str, data: st.DataObject
) -> None:
    """Checks device names nobody listed, in any spelling."""
    path = separator.join([first, *rest])
    address = "file:///" + urllib.parse.quote(path, safe="%/\\?$ ")
    assert not addresses.is_local_template(address)
    assert not addresses.is_local_template(_encoded(data, "file:///" + path))


@hypothesis.given(
    start=st.sampled_from(["file:///C:", "file:///Users", "file:///home"]),
    names=st.lists(_NAME, min_size=2, max_size=4),
    dots=st.from_regex(r"\.[. ]{0,3}", fullmatch=True),
    separator=_SEPARATOR,
    data=st.data(),
)
def test_refuses_a_step_out_of_a_folder(
    start: str,
    names: list[str],
    dots: str,
    separator: str,
    data: st.DataObject,
) -> None:
    """Checks that no path can climb to a device name."""
    place = data.draw(st.integers(0, len(names) - 1), label="place")
    path = separator.join([*names[:place], dots, *names[place:]])
    address = _encoded(data, f"{start}{separator}{path}")
    assert not addresses.is_local_template(address)
