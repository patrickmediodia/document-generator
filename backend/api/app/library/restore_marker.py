"""Remembers on the disk that a restore has begun and not finished.

Until then the `files` folder may hold files that no record names. The next
start removes them, which it never does without the marker. The marker says
which of them may go:

- `copies` has the files that each restored copy names. A database that names
  exactly those is that copy, so the restore had put it in place, and every
  other file goes, as at the end of a restore.
- `added` has the files that a restore puts in and that were not there. With
  any other database only these go. The backup folder has them.

A restore over an unfinished one adds to both.
"""

from typing import Annotated

import pydantic

from app import errors
from app.library import file_folder

NAME = "restore.unfinished"
_Fingerprint = Annotated[
    str, pydantic.StringConstraints(pattern=r"^[0-9a-f]{64}$")
]


class Marker(pydantic.BaseModel):
    """What unfinished restores have done, or were about to do.

    Attributes:
        copies: The fingerprints that each copy names.
        added: Those of the files that were not there before.
    """

    copies: list[set[_Fingerprint]]
    added: set[_Fingerprint]


def read(library: file_folder.FileFolder) -> Marker | None:
    """Reads the marker.

    Returns:
        What it says, or None if there is no unfinished restore.

    Raises:
        UnreadableMarkerError: It is there, and cannot be read as a whole.
    """
    try:
        content = (library.directory / NAME).read_bytes()
        return Marker.model_validate_json(content)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise errors.UnreadableMarkerError(
            f"{NAME} cannot be read ({type(error).__name__})"
        ) from error


def write(
    library: file_folder.FileFolder, copy: set[str], added: set[str]
) -> None:
    """Puts the marker on the disk, before the first file is put back.

    It is the old one or the whole new one, whatever stops this.

    Args:
        library: The files.
        copy: The fingerprints that the copy names.
        added: Those of them whose files are not there yet.

    Raises:
        StorageError: It cannot be written, or may not stay through a power
            cut.
    """
    try:
        earlier = read(library)
    except errors.UnreadableMarkerError:
        # What it said is lost. Its files stay until a restore finishes.
        earlier = None
    marker = earlier or Marker(copies=[], added=set())
    if copy not in marker.copies:
        marker.copies.append(copy)
    marker.added |= added
    file_folder.write_whole(
        library.directory / NAME, marker.model_dump_json().encode()
    )
    library.flush()


def remove(library: file_folder.FileFolder) -> None:
    """Removes the marker, once the files that may go are gone.

    Raises:
        OSError: It cannot be removed.
    """
    (library.directory / NAME).unlink(missing_ok=True)
