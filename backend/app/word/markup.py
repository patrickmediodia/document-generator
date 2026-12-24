"""Names the XML namespaces that several modules read."""

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
COMPATIBILITY = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
OFFICE_VML = "{urn:schemas-microsoft-com:office:office}"
# Without braces, because relationship types start with it too.
OFFICE_RELATIONSHIPS = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
)
