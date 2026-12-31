"""Measures isolated Writer runs on blank two-page documents."""

import base64
import hashlib
import io
import json
import os
import pathlib
import signal
import stat
import sys
import time
import zipfile

from converter_service import (
    conversion,
    ending,
    leftovers,
    own_settings,
    privacy,
)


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
    if not all(
        type(side) is int and 2880 <= side <= 31680 for side in (width, height)
    ):
        raise ValueError("invalid page size")
    extent = max(width, height)
    dimensions = (
        round(width * 512 / extent) - 1,
        round(height * 512 / extent) - 1,
    )
    if not all(1 <= side <= 511 for side in dimensions):
        raise ValueError("invalid pixel request")
    return dimensions


def export(
    document: bytes, spec: str, deadline: float, sample: bool, fault: str = ""
) -> bytes:
    """Returns one bounded export after cleaning up the Writer session."""
    start = time.monotonic()
    original = own_settings.read()
    args = list(conversion._prepare(document))
    args[args.index("pdf:writer_pdf_Export")] = spec
    process = conversion._start(tuple(args))
    os.sched_setscheduler(process, os.SCHED_IDLE, os.sched_param(0))
    if fault:
        os.kill(process, signal.SIGSTOP)
        stopped = os.waitid(
            os.P_PID, process, os.WSTOPPED | os.WEXITED | os.WNOWAIT
        )
        assert stopped.si_code == os.CLD_STOPPED
    maps = pathlib.Path(f"/proc/{process}/maps")
    loaded: set[str] = set()
    while fault != "interrupt" and time.monotonic() < deadline:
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
    if fault:
        assert os.waitstatus_to_exitcode(statuses[process]) == -signal.SIGKILL
        leftovers.empty()
        assert own_settings.read() == original and not conversion.WORK.exists()
        assert time.monotonic() < deadline + 2
        print(fault, spec[:3], "clean", file=sys.stderr)
        return b""
    if spec.startswith("pdf") or sys.argv[1] in ("draw", "blank"):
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


def picture(x: int, y: int) -> str:
    """Returns the fixed request for a previously measured page."""
    options = {"PageNumber": 1, "PixelWidth": x, "PixelHeight": y}
    params = {k: {"type": "long", "value": str(v)} for k, v in options.items()}
    return "png:writer_png_Export:" + json.dumps(params)


def blanks() -> None:
    """Exercises recovery and shared deadlines on checked synthetic blanks."""
    for invalid in (0, 1, -1, 31681, 12000.5, float("inf"), float("nan")):
        for pair in ((invalid, 15840), (12240, invalid)):
            try:
                settings(*pair)
            except ValueError:
                continue
            raise AssertionError("unsafe page accepted")
    for index, line in enumerate(sys.stdin):
        label, w, h, encoded = line.split()
        document = base64.b64decode(encoded, validate=True)
        x, y = settings(int(w), int(h))
        pdf_spec = "pdf:writer_pdf_Export"
        png_spec = picture(x, y)
        if index == 0:
            export(
                document, pdf_spec, time.monotonic() + 20, False, "interrupt"
            )
        deadline = time.monotonic() + 20
        pdf = export(document, pdf_spec, deadline, False)
        assert pdf.startswith(b"%PDF-")
        if index == 0:
            export(document, png_spec, deadline, False, "interrupt")
            export(document, png_spec, deadline, False, "expiry")
            assert time.monotonic() >= deadline
            deadline = time.monotonic() + 20
        png = export(document, png_spec, deadline, False)
        assert png
        print(
            label,
            x + 1,
            y + 1,
            base64.b64encode(pdf).decode(),
            base64.b64encode(png).decode(),
        )


def main() -> None:
    """Sends synthetic results only to the sealed comparison process."""
    mode = sys.argv[1]
    assert os.getpid() == 1 and os.getuid() == 10001
    privacy.forbid_reading()
    if mode == "blank":
        blanks()
        return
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
            png = export(document, picture(x, y), deadline, sample)
            assert bool(png) == (mode == "draw")
        print(
            x + 1,
            y + 1,
            base64.b64encode(pdf).decode(),
            base64.b64encode(png).decode(),
        )


if __name__ == "__main__":
    main()
