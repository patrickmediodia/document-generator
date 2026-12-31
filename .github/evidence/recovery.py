"""Verify stopped emergency copies and move only owned data to a private volume."""

import hashlib
import pathlib
import shutil
import subprocess
import sys

data = pathlib.Path("/data")
private = pathlib.Path("/run/converter-4") / "detached"
copy = pathlib.Path("/backup/library")
reserved = {
    "gallery",
    "gallery.owner",
    "gallery.key",
    "gallery.key.part",
    "gallery.retired",
}
phase, emergency, deleted = sys.argv[1:]


def hashes(path: pathlib.Path) -> dict[str, str]:
    return {
        str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in path.rglob("*")
        if p.is_file()
    }


def originals() -> dict[str, tuple[int, str]]:
    return {
        name: ((data / name).stat().st_ino, digest)
        for name, digest in hashes(data).items()
        if name.split("/")[0] not in reserved
    }


def marker(path: pathlib.Path) -> bytes:
    value = (path / "gallery.owner").read_bytes()
    assert value == (path / "gallery/owner").read_bytes()
    assert value.startswith(b"Private blank PDF gallery v1\n")
    assert (path / "gallery.key").stat().st_size
    return value


def detached() -> None:
    assert not any((data / name).exists() for name in reserved)
    marker(private)
    assert (private / "gallery" / (deleted + ".pdf")).is_file()


before = originals()
assert "templates.sqlite3" in before and any(
    n.startswith("files/") for n in before
)
if phase == "Rollback":
    detached()
else:
    current = marker(data)
    assert not list((data / "gallery").glob("*.lease"))
    assert not (data / "gallery/stage").exists()
    if phase == "Upgrade":
        assert marker(private) != current
        assert not (data / "gallery" / (deleted + ".pdf")).exists()
        assert (private / "gallery" / (deleted + ".pdf")).exists()
        print(
            "fresh ownership, deleted record absent, detached data still private"
        )
    if phase == "Restart":
        assert (data / "gallery.retired").stat().st_size == 32
        (data / "gallery.key.part").write_bytes(b"synthetic stopped fixture")
        assert reserved.issubset(p.name for p in data.iterdir())

# Run the candidate guide's exact Python snippet under each image.
subprocess.run([sys.executable, "-c", emergency, str(copy)], check=True)
assert hashes(copy) == {n: h for n, (_, h) in before.items()}
assert not any((copy / name).exists() for name in reserved)
print(
    phase,
    "emergency copy matched",
    len(before),
    "original and recovery files, no gallery paths",
)
if phase == "Restart":
    private.mkdir(mode=0o700)
    for name in sorted(reserved):
        shutil.move(data / name, private / name)
    detached()
    print(
        "detached all five paths outside library and backups, original inodes and hashes unchanged"
    )
assert originals() == before
