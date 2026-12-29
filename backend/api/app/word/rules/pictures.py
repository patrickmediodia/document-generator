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
_XML = re.compile(rb"(?:\xef\xbb\xbf|\xff\xfe|\xfe\xff)?[\0 \t\r\n]*<")
_METAFILES = {
    "EMF": rb"\x01\x00\x00\x00.{36} EMF",
    "WMF": rb"[\x01\x02]\x00\x09\x00",
    "placeable WMF": rb"\xd7\xcd\xc6\x9a",
}
_EMF_SIGNATURE_END = 44
_RASTERS = {
    "BMP": rb"BM",
    "GIF": rb"GIF8[79]a",
    "ICO": rb"\x00\x00\x01\x00",
    "JPEG": rb"\xff\xd8\xff",
    "JPEG 2000": rb"\x00\x00\x00\x0cjP  \r\n\x87\n",
    "JPEG 2000 codestream": rb"\xff\x4f\xff\x51",
    "JPEG XR": rb"II\xbc[\x00\x01]",
    "PCX": rb"\n[\x00\x02-\x05][\x00\x01]",
    "PNG": rb"\x89PNG\r\n\x1a\n",
    "TIFF": rb"II\*\x00|MM\x00\*",
    "WebP": rb"RIFF.{4}WEBP",
}
_METAFILE = re.compile(b"|".join(_METAFILES.values()), re.DOTALL)
_RASTER = re.compile(b"|".join(_RASTERS.values()), re.DOTALL)
_GZIP_WINDOW = 16 + zlib.MAX_WBITS


def _is_compressed_metafile(start: bytes) -> bool:
    """Tells whether a metafile is in a gzip stream.

    Returns:
        True if one is.
    """
    unpacker = zlib.decompressobj(_GZIP_WINDOW)
    try:
        unpacked = unpacker.decompress(start, _EMF_SIGNATURE_END)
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


def is_xml(start: bytes) -> bool:
    """Tells whether a picture is XML, which only an SVG drawing can be.

    Returns:
        True if it is.
    """
    return _XML.match(start) is not None


def check(start: bytes) -> None:
    """Refuses a picture that is not in an allowed format.

    XML passes, to be judged as a drawing, and so does an empty picture, which
    draws nothing.

    Args:
        start: The picture's first `START_BYTES` bytes.

    Raises:
        errors.RefusedError: It starts as no allowed format does.
    """
    if start and not (
        is_xml(start)
        or _RASTER.match(start)
        or _METAFILE.match(start)
        or _is_compressed_metafile(start)
    ):
        raise errors.RefusedError(*refusals.PICTURE)
