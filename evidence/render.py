"""Measures a fresh first-page render and checks the decoded raster."""

import hashlib
import io
import math
import pathlib
import resource
import sys
import time
import unittest

START = time.monotonic()
CHECK = unittest.TestCase()


def report(*values: object) -> None:
    """Writes only measurement and inventory fields."""
    sys.stdout.write(" ".join(map(str, values)) + "\n")


def render() -> None:
    """Times imports and encoding, then verifies the Writer fixture."""
    import pypdfium2

    data = sys.stdin.buffer.read(1048577)
    CHECK.assertTrue(data.startswith(b"%PDF-") and len(data) <= 1048576)
    with pypdfium2.PdfDocument(data) as document:
        CHECK.assertTrue(len(document) == 2)
        page = document[0]
        size = page.get_size()
        CHECK.assertTrue(
            all(math.isfinite(value) and value > 0 for value in size)
        )
        scale = 512 / max(size)
        dimensions = tuple(math.ceil(value * scale) for value in size)
        CHECK.assertTrue(dimensions == (256, 512))
        bitmap = page.render(scale=scale)
        CHECK.assertTrue((bitmap.width, bitmap.height) == dimensions)
        output = io.BytesIO()
        bitmap.to_pil().convert("RGB").save(output, format="PNG")
        elapsed = round((time.monotonic() - START) * 1000)
        bitmap.close()
        page.close()
    verify_png(output.getvalue(), dimensions)
    report("elapsed_ms", elapsed, "peak_KiB", resource.getrusage(0).ru_maxrss)


def verify_png(png: bytes, dimensions: tuple[int, ...]) -> None:
    """Checks the PNG encoding and samples the first-page band and paper."""
    from PIL import Image

    CHECK.assertTrue(len(png) <= 128 * 1024)
    with Image.open(io.BytesIO(png)) as result:
        CHECK.assertTrue(result.format == "PNG" and result.mode == "RGB")
        CHECK.assertTrue(result.size == dimensions and result.n_frames == 1)
        CHECK.assertTrue(result.getpixel((128, 60)) == (34, 68, 136))
        CHECK.assertTrue(result.getpixel((128, 300)) == (255, 255, 255))
        report("pixels", hashlib.sha256(result.tobytes()).hexdigest())
    report("PNG bytes", len(png), "sha256", hashlib.sha256(png).hexdigest())
    if len(sys.argv) > 1:
        mapped = pathlib.Path("/proc/self/maps").read_text().splitlines()
        for library in sorted(
            {line.split()[-1] for line in mapped if ".so" in line}
        ):
            report("mapped", library)
        report(
            "memory_peak",
            pathlib.Path("/sys/fs/cgroup/memory.peak").read_text(),
        )


if __name__ == "__main__":
    render()
