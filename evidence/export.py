"""Measures isolated Writer runs on blank two-page documents."""

import base64
import hashlib
import io
import json
import os
import pathlib
import stat
import sys
import time
import zipfile

from converter_service import conversion, ending, leftovers, own_settings, privacy


def fixture(width: int, height: int) -> bytes:
    """Returns a two-page DOCX with distinct page markers."""
    orientation = "portrait" if width < height else "landscape"
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as doc:
        doc.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.'
            'openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.'
            'openxmlformats-package.relationships+xml"/></Types>',
        )
        doc.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" Type="http://schemas.'
            'openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            "</Relationships>",
        )
        doc.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:rPr><w:color w:val="FF0000"/><w:sz w:val="48"/>'
            '</w:rPr><w:t>FIRST</w:t><w:br w:type="page"/></w:r><w:r><w:rPr>'
            '<w:color w:val="0000FF"/><w:sz w:val="48"/></w:rPr><w:t>LAST</w:t>'
            f'</w:r></w:p><w:sectPr><w:pgSz w:w="{width}" w:h="{height}" '
            f'w:orient="{orientation}"/><w:pgMar w:top="720" w:left="720" '
            'w:right="720" w:bottom="720"/></w:sectPr></w:body></w:document>',
        )
    return stream.getvalue()


def settings(width: int, height: int) -> tuple[int, int]:
    """Returns bounded filter arguments for known, unambiguous fixture sizes."""
    assert 0 < width <= 31680 and 0 < height <= 31680
    extent = max(width, height)
    dimensions = (round(width * 512 / extent) - 1, round(height * 512 / extent) - 1)
    assert all(1 <= side <= 511 for side in dimensions)
    return dimensions


def export(document: bytes, spec: str, deadline: float, sample: bool) -> bytes:
    """Returns one bounded export after cleaning up the Writer session."""
    start = time.monotonic()
    original = own_settings.read()
    args = list(conversion._prepare(document))
    args[args.index("pdf:writer_pdf_Export")] = spec
    process = conversion._start(tuple(args))
    os.sched_setscheduler(process, os.SCHED_IDLE, os.sched_param(0))
    maps = pathlib.Path(f"/proc/{process}/maps")
    loaded: set[str] = set()
    while time.monotonic() < deadline:
        if os.waitid(os.P_PID, process, os.WEXITED | os.WNOWAIT | os.WNOHANG):
            break
        if sample:
            loaded.update(
                line.split()[-1]
                for line in maps.read_text().splitlines()
                if ".so" in line
            )
        time.sleep(0.01)
    statuses = ending.end_all_others()
    print("wait status", statuses[process], file=sys.stderr)
    if spec.startswith("pdf") or sys.argv[1] == "draw":
        assert statuses[process] == 0
    path = conversion.WORK / ("document." + spec[:3])
    data = b""
    if path.exists():
        with os.fdopen(
            os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as file:
            assert stat.S_ISREG(os.fstat(file.fileno()).st_mode)
            limit = 131072 if spec.startswith("png") else 1048576
            data = file.read(limit + 1)
            assert len(data) <= limit
    leftovers.empty()
    assert own_settings.read() == original and not conversion.WORK.exists()
    elapsed = time.monotonic() - start
    assert time.monotonic() < deadline
    peak = pathlib.Path("/sys/fs/cgroup/memory.peak").read_text().strip()
    print(
        spec,
        round(elapsed, 3),
        "peak_bytes",
        peak,
        len(data),
        hashlib.sha256(data).hexdigest(),
        file=sys.stderr,
    )
    if loaded:
        print("sampled", spec[:3], *sorted(loaded), file=sys.stderr)
    return data


def main() -> None:
    """Sends synthetic results only to the sealed comparison process."""
    mode = sys.argv[1]
    assert os.getpid() == 1 and os.getuid() == 10001
    privacy.forbid_reading()
    for width, height in [(5760, 11520), (15840, 12240), (11906, 16838)]:
        document = fixture(width, height)
        deadline = time.monotonic() + 20
        sample = len(sys.argv) > 2 and width == 5760
        print("twips", width, height, mode, file=sys.stderr)
        pdf = export(document, "pdf:writer_pdf_Export", deadline, sample)
        assert pdf.startswith(b"%PDF-")
        x, y = settings(width, height)
        png = b""
        if mode != "pdf":
            options = {"PageNumber": 1, "PixelWidth": x, "PixelHeight": y}
            params = {k: {"type": "long", "value": str(v)} for k, v in options.items()}
            png = export(
                document,
                "png:writer_png_Export:" + json.dumps(params),
                deadline,
                sample,
            )
            assert bool(png) == (mode == "draw")
        print(
            x + 1, y + 1, base64.b64encode(pdf).decode(), base64.b64encode(png).decode()
        )


if __name__ == "__main__":
    main()
