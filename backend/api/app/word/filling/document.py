"""Fills every place in the parts of a document."""

from collections.abc import Iterator, Mapping

from lxml import etree

from app.word import markup
from app.word.fields import date_styles
from app.word.filling import checkboxes
from app.word.filling import content
from app.word.filling import controls
from app.word.filling import gallery
from app.word.filling import order as orders
from app.word.filling import text_markers
from app.word.places import place_finder
from app.word.places import places


class _Filler:
    """Writes the answers into places, one after another."""

    def __init__(self, order: orders.Order, language: str | None) -> None:
        self._values = order.values
        self._kinds = order.kinds
        self._kept = order.kept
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

    def _keep(self, place: places.Place) -> bool:
        """Leaves a place as it is, but for its tie to stored data.

        The answer is what the control shows, so stored data must not replace
        that text.

        Returns:
            True if the place was written.
        """
        if place.slices:
            return False
        properties = markup.child_of(place.element, f"{markup.WORD}sdtPr")
        return content.unbind(properties)

    def fill(self, place: places.Place) -> bool:
        """Writes the answer of one place.

        A place can be of another kind than its field only in the second form of
        a text box that says something else than the first, and stays as it is.

        Returns:
            True if the place was written.
        """
        if self._kinds.get(place.key) is not place.kind:
            return False
        if place.key in self._kept:
            return self._keep(place)
        value = self._values[place.key]
        if isinstance(value, bool):
            checkboxes.write(place.element, ticked=value)
            return True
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
    filler = _Filler(order, language)
    changed: set[str] = set()
    current = ""
    blanks: list[places.Place] = []

    def read() -> Iterator[etree._Element]:
        nonlocal current
        for name, root in roots.items():
            current = name
            yield root

    for found in place_finder.find(read()):
        if not isinstance(found, places.Place):
            continue
        if order.for_gallery and gallery.needs_blank(
            found, order.kinds.get(found.key)
        ):
            blanks.append(found)
            changed.add(current)
        elif filler.fill(found):
            changed.add(current)
    filler.markers.finish()
    if order.for_gallery:
        gallery.flatten(blanks, roots.values())
    return changed
