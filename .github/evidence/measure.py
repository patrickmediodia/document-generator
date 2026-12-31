"""Drive disposable pairs of images and check traces, outputs and rollback."""

import base64
import functools
import hashlib
import json
import pathlib
import subprocess
import time
import uuid

import documents

root = pathlib.Path(__file__).parent
prefix = "evidence-" + uuid.uuid4().hex[:10]
app = prefix + "-app"
flags = [
    "--network=none",
    "--read-only",
    "--cap-drop=all",
    "--security-opt=no-new-privileges",
]
keys = {}
base = "81f4dfc"
head = "4e9671d"


def docker(*args: str) -> bytes:
    try:
        return subprocess.check_output(["docker", *args], timeout=145)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise RuntimeError(f"Docker {args[0]} failed") from None


def logs(name: str) -> bytes:
    return subprocess.check_output(
        ["docker", "logs", name], stderr=subprocess.STDOUT, timeout=10
    )


@functools.cache
def source(name: str) -> bytes:
    return documents.docx(
        documents.paragraph(name + " {{text}}")
        + "<w:p>"
        + documents.control(
            documents.TEXT,
            documents.paragraph_run("OriginalStart"),
            tag="control",
        )
        + "</w:p>"
    )


def content(encoded: str) -> bytes:
    pdf = base64.b64decode(encoded, validate=True)
    assert pdf.startswith(b"%PDF-")
    text = subprocess.check_output(
        ["pdftotext", "-", "-"], input=pdf, timeout=10
    )
    assert b"OriginalStart" not in text
    return text


def trace(log: bytes, count: int, mode: str) -> None:
    events = []
    for line in log.splitlines():
        if line.startswith(b"TRACE "):
            _, ms, kind, value = line.decode().split()
            events.append((kind, int(value), float(ms)))
    print("events (kind, value, ms)", events)

    def values(kind: str) -> list[int]:
        return [v for k, v, _ in events if k == kind]

    def times(kind: str) -> list[float]:
        return [t for k, _, t in events if k == kind]

    assert values("alive") == [0] and 1 <= values("peak")[0] <= 4
    assert values("app.word.check") and values("app.word.fill")
    if not count:
        assert (
            not values("send") and not values("ready") and not values("queue")
        )
        return
    assert len(values("ready")) == count + 3 + int(mode != "base")
    assert sorted(values("queue")) == sorted(values("done")) == [1, 2, 3]
    assert values("queue") == [v for v in values("send") if v]
    print(
        "queue-to-PDF ms",
        [
            round(times("done")[values("done").index(i)] - t, 2)
            for i, t in zip(values("queue"), times("queue"))
        ],
    )
    if mode == "base":
        assert not values("stop")
        return
    assert len(values("blank")) == 1 and values("send")[0] == 0
    assert values("stop") == values("blank") and values("released") == [0]
    stop = times("stop")[0]
    ready = next(
        t
        for k, v, t in events
        if k == "ready" and v == values("blank")[0] and t > stop
    )
    index = int(count == 4)
    waiter = times("queue")[index]
    assert (
        times("blank")[0] <= waiter <= stop < ready <= times("send")[index + 1]
    )
    assert times("released")[0] >= ready
    print(
        "wait-to-stop / stop-to-ready ms",
        round(stop - waiter, 2),
        round(ready - stop, 2),
    )
    if mode == "retry":
        assert times("preparing")[0] - times("refused")[0] >= 30000


def probe(mode: str, name: str, count: int) -> None:
    raw = docker(
        "exec",
        app,
        "python",
        "-c",
        (root / "probe.py").read_text(),
        mode,
        name,
        base64.b64encode(source(name)).decode(),
        json.dumps(keys),
        str(count),
    )
    if name == "Load":
        results = json.loads(raw)
        assert len(results) == 4
        if count:
            for i, item in enumerate(results[:3]):
                assert f"SecretAnswer{i}".encode() in content(item)
        return
    ids, out = json.loads(raw)
    assert set(ids) == set(out) == set(keys) | {name}
    assert all(ids[n] == k for n, k in keys.items())
    keys.update(ids)
    for label, record in out.items():
        assert record["hash"] == hashlib.sha256(source(label)).hexdigest()
        for kind in ["blank", "pdf"] if mode == "candidate" else ["pdf"]:
            text = content(record[kind])
            assert label.encode() in text
            assert (b"SecretAnswer" in text) == (kind == "pdf")
            print(label, kind, "verified", record["hash"])


def phase(mode: str, count: int, name: str = "Load") -> None:
    rev = base if mode in ("base", "rollback") else head
    image = "gallery-app-" + rev
    converter = "gallery-converter-" + rev
    print(
        mode,
        count,
        name,
        docker(
            "image", "inspect", "--format={{.Id}}", image, converter
        ).decode(),
    )
    volume = prefix + ("-load" if name == "Load" else "-data")
    sockets = [prefix + str(i) for i in range(count)]
    folders = [f"/run/converter-{i + 1}" for i in range(count)]
    mounts = ["-v", volume + ":/data"]
    for sock, folder in zip(sockets, folders):
        mounts.extend(["-v", sock + ":" + folder])
    if count:
        mounts.extend(["-e", "DOCGEN_CONVERTER_FOLDERS=" + ":".join(folders)])
    command = (
        ["python", "-c", (root / "observe.py").read_text(), mode, str(count)]
        if name == "Load"
        else []
    )
    started = []
    try:
        docker(
            "run",
            "-d",
            "--name",
            app,
            *flags,
            *mounts,
            "--pids-limit=128",
            "--memory=5g",
            "--memory-swap=5g",
            image,
            *command,
        )
        started.append(app)
        for sock in sockets:
            docker(
                "run",
                "-d",
                "--name",
                sock,
                *flags,
                "--tmpfs=/tmp:size=1g,mode=1777",
                "--pids-limit=64",
                "--memory=1g",
                "--memory-swap=1g",
                "--cpus=2",
                "--cpu-shares=256",
                "-v",
                sock + ":/run/converter:ro",
                converter,
            )
            started.append(sock)
        if name == "Load" and count:
            for _ in range(100):
                if logs(app).count(b" ready ") == count:
                    break
                time.sleep(0.15)
            else:
                raise RuntimeError("missing converter")
        probe(mode, name, count)
        for item in started:
            print(
                item,
                docker(
                    "exec",
                    item,
                    "python",
                    "-c",
                    (root / "limits.py").read_text(),
                    "app" if item == app else "converter",
                ).decode(),
            )
        for item in started:
            docker("stop", "-t", "70", item)
            log = logs(item)
            assert all(
                token not in log
                for token in [
                    b"SecretAnswer",
                    b"OriginalStart",
                    b"%PDF-",
                    b"Legacy",
                    b"Latest",
                    b"Rollback",
                ]
            )
            if item == app:
                assert b"Application shutdown complete" in log
                if name == "Load":
                    trace(log, count, mode)
    finally:
        if started:
            docker("rm", "-f", *started)
            if sockets:
                docker("volume", "rm", *sockets)
            if name == "Load":
                docker("volume", "rm", volume)
    if name == "Latest":
        command_text = """import pathlib
p=pathlib.Path('/data')
files={f:f.stat().st_ino for f in p.iterdir() if f.name!='gallery'}
assert all((p/f).exists() for f in ['gallery.key','files','templates.sqlite3'])
(p/'gallery').rename(p/'detached-gallery')
assert all(f.stat().st_ino==inode for f,inode in files.items())
print('detached gallery only, other inodes unchanged')"""
        print(
            docker(
                "run",
                "--rm",
                *flags,
                "-v",
                volume + ":/data",
                image,
                "python",
                "-c",
                command_text,
            ).decode()
        )


if __name__ == "__main__":
    for peers in [0, 1, 4]:
        phase("base", peers)
        phase("candidate", peers)
        if peers:
            phase("retry", peers)
    try:
        phase("base", 1, "Legacy")
        phase("candidate", 1, "Latest")
        phase("rollback", 1, "Rollback")
    finally:
        docker("volume", "rm", prefix + "-data")
