"""Compares the app's field rules with the Lean model on random documents.

The app can be stricter than the model, and must never be looser. The model is
a program built from `tests/proofs/`, named by `FIELD_MODEL`. With
`FIELD_MODEL_DOCUMENTS`, that many documents of each kind are drawn from a new
seed. Otherwise every run draws the same ones.
"""

from collections.abc import Callable, Iterator
import os

import field_documents as docs
import field_model
import field_translation
import hypothesis
from hypothesis import strategies as st
from lxml import etree
import pytest

from app import errors
from app.word.rules import addresses
from app.word.rules import field_codes
from app.word.rules import instructions

pytestmark = pytest.mark.skipif(
    "FIELD_MODEL" not in os.environ,
    reason="FIELD_MODEL does not name the built Lean model. To build it and "
    "compare, run scripts/check-proofs.sh",
)

_LONGER = os.environ.get("FIELD_MODEL_DOCUMENTS")
_DOCUMENTS = (
    (docs.fields(), 2000),
    (docs.edited(), 1000),
    (docs.disorder(), 500),
    (docs.links(), 500),
    (docs.parted(), 500),
)


def _letters(text: str) -> docs.Mark:
    return docs.Mark("char", text)


_BEGIN = docs.Mark("begin")
_FINISH = docs.Mark("finish")
# Documents that once told the app and a model apart. Add the ones that fail.
_KNOWN: tuple[tuple[docs.Node, ...], ...] = (
    # Safe with every change accepted or rejected, and not with one of each.
    (
        _BEGIN,
        docs.Change("del", (_letters("PAGE "),)),
        docs.Change("ins", (_letters("DATE "),)),
        _letters("INCLUDETEXT x"),
        _FINISH,
    ),
    # One author's changes of two dates, which can be accepted one at a time.
    (
        docs.Change("ins", (_BEGIN,), shares_author=True),
        docs.Change("ins", (_FINISH,), shares_author=True),
    ),
    # Text typed over: two changes that only their kinds tell apart.
    (
        _BEGIN,
        docs.Replacement(
            docs.Change("ins", (_letters("PAGE "),)),
            docs.Change("del", (_letters("INCLUDETEXT x"),)),
        ),
        _FINISH,
    ),
    # A space that is not an ASCII one ends a code.
    (_BEGIN, _letters("PAGE\xa0"), _FINISH),
    # The same space in a link's arguments, which the app refuses.
    (_BEGIN, _letters('HYPERLINK \\o\xa0"file:x"'), _FINISH),
    # The same space written as ordinary text.
    (
        _BEGIN,
        _letters("HYPERLINK \\o "),
        docs.Mark("space", "\xa0"),
        _letters('"file:x"'),
        _FINISH,
    ),
    # Two insertions with a symbol between, which can be rejected one at a time.
    (
        docs.Parted(
            docs.Change(
                "ins", (_BEGIN, _letters("PAGE"), docs.Mark("separate"))
            ),
            docs.Mark("object"),
            docs.Change("ins", (_FINISH,)),
        ),
    ),
    # The same with an empty equation between, which shows nothing.
    (
        docs.Parted(
            docs.Change(
                "ins", (_BEGIN, _letters("PAGE"), docs.Mark("separate"))
            ),
            docs.Mark("equation"),
            docs.Change("ins", (_FINISH,)),
        ),
    ),
)


@pytest.fixture(name="model", scope="module")
def _model() -> Iterator[field_model.Model]:
    with field_model.Model(os.environ["FIELD_MODEL"]) as model:
        yield model


def _compare(model: field_model.Model, nodes: tuple[docs.Node, ...]) -> bool:
    """Fails if the app accepts a document that the model refuses.

    Returns:
        True if the app accepts it.
    """
    xml = field_translation.to_xml(nodes)
    line = field_translation.to_model(nodes)
    safe = model.accepts(line)
    try:
        instructions.check(etree.fromstring(xml))
    except errors.RefusedError:
        return False
    assert safe, f"only the app accepts {nodes!r}\n{xml}\n{line}"
    return True


@pytest.mark.parametrize("nodes", _KNOWN)
def test_is_no_looser_on_known_documents(
    model: field_model.Model, nodes: tuple[docs.Node, ...]
) -> None:
    """Checks documents that are worth trying every time."""
    _compare(model, nodes)


def test_the_app_accepts_nothing_the_model_refuses(
    model: field_model.Model,
) -> None:
    """Compares on random documents, many of which must be accepted."""
    accepted: list[bool] = []
    with_versions: list[bool] = []

    def compare(nodes: tuple[docs.Node, ...]) -> None:
        accepted.append(_compare(model, nodes))
        with_versions.append(
            accepted[-1] and field_translation.has_choice(nodes)
        )

    for strategy, count in _DOCUMENTS:
        _run(strategy, int(_LONGER or count), compare)
    print(
        f"documents={len(accepted)} accepted={sum(accepted)} "
        f"accepted_with_versions={sum(with_versions)}"
    )
    assert len(accepted) >= (0 if _LONGER else 2000)
    # Refusing everything would pass the comparison.
    assert sum(with_versions) >= len(with_versions) / 10


def _run(
    strategy: st.SearchStrategy[tuple[docs.Node, ...]],
    count: int,
    compare: Callable[[tuple[docs.Node, ...]], None],
) -> None:
    hypothesis.settings(
        max_examples=count,
        derandomize=not _LONGER,
        deadline=None,
        database=None,
        suppress_health_check=[hypothesis.HealthCheck.too_slow],
    )(hypothesis.given(strategy)(compare))()


@pytest.mark.parametrize("code", sorted(field_codes._LISTED_CODES))  # pylint: disable=protected-access
def test_the_model_lists_every_code_the_app_lists(
    model: field_model.Model, code: str
) -> None:
    """Checks a code that no random document might draw."""
    # The model keeps its own list, so that a code added to the app shows.
    nodes = (_BEGIN, _letters(code), _FINISH)

    assert model.accepts(field_translation.to_model(nodes))


@pytest.mark.parametrize("scheme", addresses.SCHEMES)
def test_the_model_allows_every_scheme_the_app_allows(
    model: field_model.Model, scheme: str
) -> None:
    """Checks a scheme that no random link might draw."""
    nodes = (_BEGIN, _letters(f"HYPERLINK {scheme}:a"), _FINISH)

    assert model.accepts(field_translation.to_model(nodes))
