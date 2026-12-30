"""Words the refusals of a file's contents and structure.

Each is the code and message of a `RefusedError`, and says what was found and
what to do. No message repeats an address or text from the document. Refusals
about the list of fields are worded in fields/notices.py, except the limit on
their number, which fields/field_list.py words.
"""

from app import errors
from app import shared_models


def _unsafe(found: str, remedy: str) -> tuple[shared_models.ErrorCode, str]:
    return (
        shared_models.ErrorCode.UNSAFE_CONTENT,
        f"The document {found}. {remedy}, then upload the document again.",
    )


NOT_WORD = (
    shared_models.ErrorCode.NOT_WORD_DOCUMENT,
    (
        "This is not a Word document that can be used. Save it in Word as a "
        ".docx or .dotx file, without a password and not as Strict Open XML, "
        "then upload it."
    ),
)
DAMAGED = (
    shared_models.ErrorCode.DAMAGED_FILE,
    (
        "The file is damaged. Open it in Word, save it again as a new file, "
        "then upload that file."
    ),
)
TOO_LARGE = (
    shared_models.ErrorCode.CONTENTS_TOO_LARGE,
    (
        "The document holds too much. Make it smaller, for example by "
        "removing pages or pictures, then upload it again."
    ),
)
MACROS = (
    shared_models.ErrorCode.CONTAINS_MACROS,
    (
        "The document contains macros. Save it in Word as a .docx or .dotx "
        "file, which leaves macros out, then upload it."
    ),
)
EMBEDDED_OBJECT = _unsafe(
    "holds an embedded object, control or imported file",
    "Remove it in Word",
)
LINKED_CONTENT = _unsafe(
    "holds a linked picture or other linked content",
    "Embed or remove it in Word",
)
MISLABELLED = _unsafe(
    "has a part that is not what it is labelled as",
    "Save it in Word as a new file",
)
PICTURE = _unsafe(
    "holds a picture in a format that is not allowed, such as PDF",
    "Replace it with a PNG or JPEG picture in Word",
)
EXTRA_PART = _unsafe(
    "holds an add-in pane, toolbar or other extra part that is not allowed",
    "Remove it in Word, or copy the text into a new document",
)
REMOTE_TEMPLATE = _unsafe(
    "is attached to a template on the web or a network",
    "In Word, change the attached template to Normal",
)
LINK = _unsafe(
    "holds a link that is not a web, email or phone address or a place in the "
    "document, such as a link to a file or shared folder",
    "Remove the link in Word",
)
FIELD = _unsafe(
    "holds a field that is not allowed, such as one that fetches or runs "
    "outside content, or one whose name another field supplies",
    (
        "Remove the field in Word, turn it into ordinary text, or accept or "
        "reject the tracked changes"
    ),
)
TOO_MANY_CHANGES = _unsafe(
    "holds a field with too many tracked changes to check",
    "In Word, accept or reject the tracked changes",
)
ONLINE_VIDEO = _unsafe(
    "holds an online video",
    "Remove the video in Word, or replace it with a link to it",
)
MAIL_MERGE = _unsafe(
    "is connected to a mail merge data source",
    "In Word, turn it back into a normal document",
)
DRAWING = _unsafe(
    "holds a drawing that refers to something outside it",
    "Replace the drawing with a picture in Word",
)
SCRIPT = _unsafe(
    "holds a drawing with a script",
    "Replace the drawing with a picture in Word",
)
WORKBOOK = _unsafe(
    "holds a chart whose workbook has outside links, data connections or "
    "embedded objects",
    "Remove them from the chart's data, or paste the chart as a picture",
)
NOT_A_CHART_WORKBOOK = _unsafe(
    "holds an embedded file that is not an ordinary chart workbook",
    "Remove it in Word",
)
TYPE_DECLARED = (
    shared_models.ErrorCode.UNSAFE_CONTENT,
    (
        "The document declares a document type, which is not allowed. Save it "
        "in Word as a new file, then upload that file."
    ),
)


def require_field(holds: bool) -> None:
    """Refuses a field that is not allowed, unless a condition holds.

    Raises:
        errors.RefusedError: The condition does not hold.
    """
    if not holds:
        raise errors.RefusedError(*FIELD)
