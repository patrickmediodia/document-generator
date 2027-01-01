"""The words and limits between the app and a converter."""

import containers
import steps

MEGABYTE = 1024 * 1024
DOCUMENT_LIMIT = 20 * MEGABYTE
RESULT_LIMIT = 25 * MEGABYTE


def _closed(result: dict[str, object]) -> bool:
    return result["line"] is None


def _refused_then_works(
    refused: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Sends something refused, then an ordinary document on a new connection.

    Returns:
        What the app saw at the refused steps.
    """
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), *refused, steps.accept(), steps.convert()]
        )
        assert converter.restarts() == 0
    assert results[-1]["answer"] == "done"
    return results[1:-2]


def test_converts_one_document_after_another() -> None:
    """Each document gets its own result, and the converter is ready again."""
    with containers.Converter() as converter:
        report = converter.app(
            [steps.accept(), steps.convert(n=1), steps.convert(n=2)]
        )
    results = report["results"]
    assert isinstance(results, list)
    accepted, first, second = results
    assert accepted["line"] == "ready"
    assert [first["answer"], second["answer"]] == ["done", "done"]
    assert first["ready"]
    assert second["ready"]
    assert first["text"].startswith("%PDF-")
    assert first["text"] != second["text"]
    # A new volume belongs to the converter's user, who started first.
    assert report["folder_owner"] == 10001


def test_accepts_a_document_at_the_size_limit() -> None:
    """A document of exactly the limit is converted."""
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), {"op": "convert", "filler": DOCUMENT_LIMIT}]
        )
    assert results[1]["answer"] == "done"


def test_refuses_one_byte_more() -> None:
    """The converter hangs up before any of the document is sent."""
    said = steps.send(f"convert {DOCUMENT_LIMIT + 1}\n")
    assert _closed(_refused_then_works([said, steps.line()])[-1])


def test_refuses_an_unknown_word() -> None:
    """Only the two words of the app are understood."""
    for text in ("hello\n", "convert\n", "convert 0\n", "convert -1\n"):
        refused = _refused_then_works([steps.send(text), steps.line()])
        assert _closed(refused[-1]), text


def test_accepts_a_line_of_32_bytes() -> None:
    """The line end counts, and leading zeros are still a length."""
    header = "convert " + "2".zfill(23) + "\n"
    assert len(header) == 32
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), steps.send(header + "xx"), steps.answer()]
        )
    assert results[2]["answer"] == "done"


def test_refuses_a_line_of_33_bytes() -> None:
    """One byte more than the limit ends the connection."""
    header = "convert " + "2".zfill(24) + "\n"
    assert len(header) == 33
    assert _closed(_refused_then_works([steps.send(header), steps.line()])[-1])


def test_refuses_a_document_that_arrives_too_slowly() -> None:
    """The whole document must arrive within 5 seconds."""
    drip = [
        step for _ in range(8) for step in (steps.send("x"), steps.sleep(1))
    ]
    refused = _refused_then_works(
        [steps.send("convert 100\n"), *drip, steps.line()]
    )
    assert _closed(refused[-1])
    assert steps.number(refused[-1], "seconds") < 1


def test_accepts_a_document_that_arrives_just_in_time() -> None:
    """A pause under 5 seconds is waited for."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.send("convert 2\nx"),
                steps.sleep(4),
                steps.send("x"),
                steps.answer(),
            ]
        )
    assert results[-1]["answer"] == "done"


def test_accepts_a_result_at_the_limit() -> None:
    """A PDF of exactly the limit is passed on."""
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), steps.convert("size", bytes=RESULT_LIMIT)]
        )
    assert results[1]["answer"] == "done"
    assert results[1]["length"] == RESULT_LIMIT


def test_refuses_a_result_over_the_limit() -> None:
    """One byte more fails, and the converter stays usable."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.convert("size", bytes=RESULT_LIMIT + 1),
                steps.convert(),
            ]
        )
    assert [result["answer"] for result in results[1:]] == ["failed", "done"]


def test_refuses_a_result_that_is_not_a_pdf() -> None:
    """A result must start like a PDF."""
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), steps.convert("text"), steps.convert()]
        )
    assert [result["answer"] for result in results[1:]] == ["failed", "done"]


def test_rejects_bad_picture_sizes() -> None:
    """Both dimensions must be bounded integers before any file is sent."""
    for pair in (
        "0 512",
        "512 -1",
        "513 512",
        "512 513",
        "nan 512",
        "512",
        "512 512 9",
    ):
        refused = _refused_then_works(
            [steps.send(f"picture 1 {pair}\n"), steps.line()]
        )
        assert _closed(refused[-1]), pair
