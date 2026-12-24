"""Checks one document in a process of its own, under limits.

Run as `python -m app.word.check`, with the file on standard input. One JSON
object comes out: an Accepted or a Refused.

The process warms up before it limits itself, because Python and its
libraries open files the first time they need some of their parts.
"""

from collections.abc import Callable
import ctypes
import io
import signal
import sys
from typing import Annotated
from typing import Literal
import zipfile

import pydantic

from app import api_models
from app import errors
from app.word import fields
from app.word import packages

# Address space, of which Python and its libraries use about 280 MB.
ADDRESS_SPACE_BYTES = 768 * 1024 * 1024
CPU_SECONDS = 12
# Ends a check that nobody waits for any more.
ALARM_SECONDS = 14
SETUP_FAILED_EXIT = 3
MAX_MESSAGE_LENGTH = 1_000
_PR_SET_DUMPABLE = 4
_Code = api_models.ErrorCode


class Accepted(pydantic.BaseModel, extra="forbid"):
    """What was found in a document that can be used."""

    fields: Annotated[
        list[api_models.TemplateField],
        pydantic.Field(min_length=1, max_length=fields.MAX_FIELDS),
    ]
    notices: Annotated[
        list[api_models.Notice],
        pydantic.Field(max_length=fields.MAX_NOTICES),
    ]


class Refused(pydantic.BaseModel, extra="forbid"):
    """Why a document cannot be used."""

    code: Literal[
        _Code.NOT_WORD_DOCUMENT,
        _Code.DAMAGED_FILE,
        _Code.CONTENTS_TOO_LARGE,
        _Code.CONTAINS_MACROS,
        _Code.UNSAFE_CONTENT,
        _Code.NO_FIELDS,
        _Code.FIELD_CONFLICT,
    ]
    message: Annotated[str, pydantic.Field(max_length=MAX_MESSAGE_LENGTH)]


Result = Accepted | Refused


def forbid_dumps() -> None:
    """Stops other processes of this user from reading this one's memory.

    It also stops this process from leaving memory dumps.

    Raises:
        OSError: The system did not allow the change.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "Cannot forbid memory dumps")


def _restrict() -> None:
    """Takes away everything a check does not need, on Linux.

    Raises:
        OSError: A limit cannot be set.
        ValueError: A limit cannot be set.
    """
    if sys.platform != "linux":
        return
    import resource  # pylint: disable=import-outside-toplevel

    forbid_dumps()
    # The kernel ignores this limit for dumps sent to a program, except for
    # the value 1. A system that allows no dumps at all cannot set it.
    core = resource.getrlimit(resource.RLIMIT_CORE)[1]
    core = 1 if core == resource.RLIM_INFINITY else min(core, 1)
    for kind, value in (
        (resource.RLIMIT_CORE, core),
        (resource.RLIMIT_CPU, CPU_SECONDS),
        (resource.RLIMIT_FSIZE, 0),
        (resource.RLIMIT_NPROC, 0),
        (resource.RLIMIT_NOFILE, 0),
        (resource.RLIMIT_AS, ADDRESS_SPACE_BYTES),
    ):
        resource.setrlimit(kind, (value, value))


def examine(content: bytes) -> Result:
    """Checks a document and finds its fields.

    Args:
        content: The file.

    Returns:
        The fields and notices, or why the file cannot be used.
    """
    try:
        scan = fields.scan(packages.open_package(content))
    except errors.RefusedError as refused:
        return Refused.model_validate(
            {"code": refused.code, "message": refused.message}
        )
    except MemoryError:
        code, message = packages.TOO_LARGE
        return Refused.model_validate({"code": code, "message": message})
    return Accepted(fields=scan.fields, notices=scan.notices)


def sample() -> bytes:
    """Builds a small document with every kind of field.

    Returns:
        The file.
    """
    word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    checkbox = "http://schemas.microsoft.com/office/word/2010/wordml"
    package = "http://schemas.openxmlformats.org/package/2006"
    office = "http://schemas.openxmlformats.org/officeDocument/2006"
    controls = "".join(
        f'<w:sdt><w:sdtPr><w:tag w:val="{tag}"/>{kind}</w:sdtPr>'
        "<w:sdtContent><w:r><w:t>x</w:t></w:r></w:sdtContent></w:sdt>"
        for tag, kind in (
            ("date", "<w:date/>"),
            ("choice", '<w:comboBox><w:listItem w:value="a"/></w:comboBox>'),
            ("checkbox", "<c:checkbox/>"),
        )
    )
    parts = {
        "[Content_Types].xml": (
            f'<Types xmlns="{package}/content-types">'
            '<Override PartName="/word/document.xml" ContentType="'
            "application/vnd.openxmlformats-officedocument."
            'wordprocessingml.document.main+xml"/></Types>'
        ),
        "_rels/.rels": (
            f'<Relationships xmlns="{package}/relationships">'
            f'<Relationship Id="r1" Type="{office}/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>'
        ),
        "word/document.xml": (
            f'<w:document xmlns:w="{word}" xmlns:c="{checkbox}"><w:body>'
            f"<w:p><w:r><w:t>{{{{text}}}}</w:t></w:r>{controls}</w:p>"
            "</w:body></w:document>"
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as output:
        for name, part in parts.items():
            output.writestr(name, part)
    return buffer.getvalue()


def main(
    examine_content: Callable[[bytes], Result] = examine,
    seconds: int = ALARM_SECONDS,
) -> None:
    """Reads a file, limits the process, checks the file and writes the result.

    Args:
        examine_content: Checks the file under the limits.
        seconds: When the process ends, whatever it is doing.
    """
    if sys.platform != "win32":
        signal.alarm(seconds)
    content = sys.stdin.buffer.read()
    if not isinstance(examine(sample()), Accepted):
        sys.exit(SETUP_FAILED_EXIT)
    code, message = packages.TOO_LARGE
    # Made while there is memory to make it with.
    too_large = (
        Refused.model_validate({"code": code, "message": message})
        .model_dump_json()
        .encode()
    )
    try:
        _restrict()
    except OSError, ValueError:
        sys.exit(SETUP_FAILED_EXIT)
    try:
        output = examine_content(content).model_dump_json().encode()
    except MemoryError:
        output = too_large
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
