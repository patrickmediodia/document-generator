"""Refuses macros and embedded objects by part name and type."""

from collections.abc import Mapping

from app import errors
from app.word import refusals


class PartTypes:
    """Judges what a package declares."""

    def _check_types(self, types: Mapping[str, str]) -> None:
        """Refuses macros and embedded objects by part name and type.

        Raises:
            errors.RefusedError: The package declares either one.
        """
        # Each distinct type is searched once, however many parts share it.
        kinds = set(types.values())
        if any(
            name.endswith(("vbaproject.bin", "vbadata.xml")) for name in types
        ) or any("macroenabled" in kind or "vba" in kind for kind in kinds):
            raise errors.RefusedError(*refusals.MACROS)
        if any("oleobject" in kind or "activex" in kind for kind in kinds):
            raise errors.RefusedError(*refusals.EMBEDDED_OBJECT)
