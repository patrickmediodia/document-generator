"""Fills every place in the parts of a document."""

from collections.abc import Mapping

from lxml import etree

from app.word import date_styles
from app.word import place_finder
from app.word import places
from app.word.filling import checkboxes
from app.word.filling import controls
from app.word.filling import order as orders
from app.word.filling import text_markers


class _Filler:
    """Writes the answers into places, one after another."""

    def __init__(self, order: orders.Order, language: str | None) -> None:
        self._values = order.values
        self._dates = {
            (date.field, date.picture, date.language): date.text
            for date in order.dates
        }
        self._language = language
        self.markers = text_markers.MarkerWriter()

    def _written(self, place: places.Place, value: str) -> str:
        if place.kind is not places.Kind.DATE:
            return value
        style = date_styles.style(place, self._language)
        key = (style.field, style.picture, style.language)
        return self._dates.get(key, value)

    def fill(self, place: places.Place) -> bool:
        """Writes the answer of one place.

        A place can lack an answer of its kind only in the second form of a
        text box that says something else than the first, and stays as it is.

        Returns:
            True if the place was written.
        """
        value = self._values.get(place.key)
        if place.kind is places.Kind.CHECKBOX:
            if not isinstance(value, bool):
                return False
            checkboxes.write(place.element, value)
            return True
        if not isinstance(value, str):
            return False
        if place.slices:
            self.markers.write(place.slices, value)
        else:
            controls.write(place, value, self._written(place, value))
        return True


def fill(
    roots: Mapping[str, etree._Element],
    order: orders.Order,
    language: str | None,
) -> set[str]:
    """Fills the parts that can hold fields.

    Args:
        roots: The root of each part by its name, in the order they are read.
        order: What to write.
        language: The default language of the document.

    Returns:
        The names of the parts that changed.
    """
    names = {root: name for name, root in roots.items()}
    filler = _Filler(order, language)
    changed: set[str] = set()
    for found in place_finder.find(list(roots.values())):
        if isinstance(found, places.Skipped):
            continue
        # Asked before writing, which takes marker elements out of the tree.
        element = found.slices[0].element if found.slices else found.element
        root = element.getroottree().getroot()
        if filler.fill(found):
            changed.add(names[root])
    filler.markers.finish()
    return changed
