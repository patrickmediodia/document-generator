"""Detaches only verified gallery storage on the stopped synthetic library."""

import pathlib
import shutil

from app.library import gallery_files
from app.library import gallery_generation


def detach(library: pathlib.Path, private: pathlib.Path) -> None:
    """Moves the disposable gallery after checking ownership and keys.

    Raises:
        RuntimeError: A staged key or a reserved path remains.
    """
    items = ("gallery", "gallery.owner", "gallery.key", "gallery.retired")
    staged = "gallery.key.part"
    with gallery_files.opened(library):
        gallery_generation.generation(library)
        gallery_generation.lease_token(library)
        if (library / staged).exists(follow_symlinks=False):
            raise RuntimeError("Unconfirmed staged key. Stop rollback.")
    for name in items:
        shutil.move(library / name, private / name)
    for name in (*items, staged):
        if (library / name).exists(follow_symlinks=False):
            raise RuntimeError(f"{name} remains. Stop rollback.")
    print("Detached private gallery and verified all reserved paths absent.")


if __name__ == "__main__":
    detach(pathlib.Path("/data"), pathlib.Path("/private"))
