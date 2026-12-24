"""Says what was found and what to remove.

No message repeats an address or text from the document.
"""

from app import api_models
from app import errors


def _unsafe(found: str, remedy: str) -> errors.RefusedError:
    return errors.RefusedError(
        api_models.ErrorCode.UNSAFE_CONTENT,
        f"The document {found}. {remedy}, then upload the document again.",
    )


def macros() -> errors.RefusedError:
    """Describes a document with macros.

    Returns:
        The refusal.
    """
    return errors.RefusedError(
        api_models.ErrorCode.CONTAINS_MACROS,
        "The document contains macros. Save it in Word as a .docx or .dotx "
        "file, which leaves macros out, then upload it.",
    )


def embedded_object() -> errors.RefusedError:
    """Describes an OLE or ActiveX object, or an imported file.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds an embedded object, control or imported file",
        "Remove it in Word",
    )


def linked_content() -> errors.RefusedError:
    """Describes content that is fetched from elsewhere.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds a linked picture or other linked content",
        "Embed or remove it in Word",
    )


def extra_part() -> errors.RefusedError:
    """Describes a kind of part that is not listed.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds an add-in pane, toolbar or other extra part that is not allowed",
        "Remove it in Word, or copy the text into a new document",
    )


def remote_template() -> errors.RefusedError:
    """Describes a template that is not on a local drive.

    Returns:
        The refusal.
    """
    return _unsafe(
        "is attached to a template on the web or a network",
        "In Word, change the attached template to Normal",
    )


def link() -> errors.RefusedError:
    """Describes a link of a kind that is not allowed.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds a link that is not a web, email or phone address or a place in "
        "the document, such as a link to a file or shared folder",
        "Remove the link in Word",
    )


def field() -> errors.RefusedError:
    """Describes a field code that is not listed.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds a field that is not allowed, such as one that fetches or runs "
        "outside content, or one whose name another field supplies",
        "Remove the field in Word, or turn it into ordinary text",
    )


def mail_merge() -> errors.RefusedError:
    """Describes a mail merge that reads from somewhere.

    Returns:
        The refusal.
    """
    return _unsafe(
        "is connected to a mail merge data source",
        "In Word, turn it back into a normal document",
    )


def drawing() -> errors.RefusedError:
    """Describes a drawing that refers to something outside.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds a drawing that refers to something outside it",
        "Replace the drawing with a picture in Word",
    )


def workbook() -> errors.RefusedError:
    """Describes a chart whose workbook reaches outside.

    Returns:
        The refusal.
    """
    return _unsafe(
        "holds a chart whose workbook has outside links, data connections or "
        "embedded objects",
        "Remove them from the chart's data, or paste the chart as a picture",
    )
