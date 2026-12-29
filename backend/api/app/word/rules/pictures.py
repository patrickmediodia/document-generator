"""Judges what a picture is by how it starts.

LibreOffice takes a picture's format from its first bytes, whatever the name,
content type and relationship call it. It copies the links of a PDF picture
into the PDF it makes, so only the formats here are accepted.
"""

import re
import zlib

from app import errors
from app.word import refusals

# More than the header of a compressed metafile takes.
START_BYTES = 1024
# A byte order mark and white space can come before the first tag.
_XML = re.compile(rb"(?:\xef\xbb\xbf|\xff\xfe|\xfe\xff)?[\0 \t\r\n]*<")
# A placeable or plain WMF, or an EMF with its signature.
_METAFILE = re.compile(
    rb"\xd7\xcd\xc6\x9a"
    rb"|[\x01\x02]\x00\x09\x00"
    rb"|\x01\x00\x00\x00.{36} EMF",
    re.DOTALL,
)
# Enough of a metafile to hold the EMF signature.
_METAFILE_BYTES = 44
_GZIP = b"\x1f\x8b"
_GZIP_WINDOW = 16 + zlib.MAX_WBITS
_RASTER = re.compile(
    rb"\x89PNG\r\n\x1a\n"
    rb"|\xff\xd8\xff"  # JPEG
    rb"|GIF8[79]a"
    rb"|BM"
    rb"|II\*\x00|MM\x00\*"  # TIFF
    rb"|II\xbc[\x00\x01]"  # JPEG XR
    rb"|RIFF.{4}WEBP"
    rb"|\x00\x00\x01\x00"  # ICO
    rb"|\n[\x00\x02-\x05][\x00\x01]"  # PCX
    rb"|\x00\x00\x00\x0cjP  \r\n\x87\n|\xff\x4f\xff\x51",  # JPEG 2000
    re.DOTALL,
)


def _is_compressed_metafile(start: bytes) -> bool:
    """Unpacks a few bytes of a gzip stream, as compressed EMF and WMF are.

    Returns:
        True if a metafile starts in it.
    """
    if not start.startswith(_GZIP):
        return False
    try:
        unpacked = zlib.decompressobj(_GZIP_WINDOW).decompress(
            start, _METAFILE_BYTES
        )
    except zlib.error:
        return False
    return _METAFILE.match(unpacked) is not None


def is_pdf(start: bytes) -> bool:
    """Tells whether LibreOffice would take a part for a PDF.

    It goes by these bytes wherever it draws the part from, so also under a
    name that the app reads otherwise.

    Returns:
        True if it would.
    """
    return start.startswith(b"%PDF-")


def is_drawing(start: bytes) -> bool:
    """Refuses a picture that is not in an allowed format.

    An empty picture draws nothing, so it is allowed.

    Args:
        start: The picture's first bytes, `START_BYTES` of them if it has that
            many.

    Returns:
        True if it is XML, which only an SVG drawing can be.

    Raises:
        errors.RefusedError: It starts as no allowed format does.
    """
    if _XML.match(start):
        return True
    if not (
        not start
        or _RASTER.match(start)
        or _METAFILE.match(start)
        or _is_compressed_metafile(start)
    ):
        raise errors.RefusedError(*refusals.PICTURE)
    return False
