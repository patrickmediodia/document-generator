"""Drive disposable pairs of images and check traces, outputs and rollback."""

import base64
import contextlib
import functools
import hashlib
import json
import logging
import pathlib
import subprocess
import time
import uuid
from collections.abc import Iterator

import documents

root = pathlib.Path(__file__).parent
prefix: str
app: str
flags = [
    "--network=none",
    "--read-only",
    "--cap-drop=all",
    "--security-opt=no-new-privileges",
]
keys = {}
base = "2e96d2e"
head = "6051671"
deleted = ""
guide = subprocess.check_output(
    ["git", "show", head + ":docs/deployment/containers.md"]
).decode()
emergency = (
    guide.split("### Emergency copy")[1]
    .split("backup -c '")[1]
    .split("' \"/backup/")[0]
)


def docker(*args: str) -> bytes:
    try:
        return subprocess.check_output(["docker", *args], timeout=285)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"Docker {args[0]} exited {exc.returncode}"
        ) from None
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Docker {args[0]} timed out") from None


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
    if name == "Burst":
        assert len(raw.splitlines()) == 4
        for line in raw.splitlines():
            results = json.loads(line)
            assert len(results) == 4
            if count:
                for i, item in enumerate(results[:3]):
                    assert f"SecretAnswer{i}".encode() in content(item)
        return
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
    disposable = name in ("Load", "Burst")
    volume = prefix + ("-load" if disposable else "-data")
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
    if name == "Burst":
        command = ["python", "-c", (root / "connected.py").read_text()]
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
        if name == "Burst" and count:
            start = time.monotonic()
            for _ in range(150):
                peers = [
                    int(line.split()[1])
                    for line in logs(app).splitlines()
                    if line.startswith(b"PEERS ")
                ]
                if peers and peers[-1] == count:
                    print(
                        "burst peer counts before upload",
                        peers,
                        "wait ms",
                        round((time.monotonic() - start) * 1000, 1),
                    )
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError(
                    f"missing converter, observed counts {peers}"
                )
        if name == "Load" and count:
            for _ in range(100):
                if logs(app).count(b" ready ") == count:
                    break
                time.sleep(0.15)
            else:
                raise RuntimeError("missing converter")
        probe(mode, name, count)
        # On disconnect the converter kills other processes, including exec
        # probes. Measure after requests drain and before any service stops.
        for item in started:
            print("checking limits", item)
            docker(
                "exec",
                item,
                "python",
                "-c",
                (root / "limits.py").read_text(),
                "app" if item == app else "converter",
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
                    b"Burst",
                    b"Upgrade",
                    b"Restart",
                ]
            )
            if item == app:
                assert b"Application shutdown complete" in log
                if name == "Load":
                    trace(log, count, mode)
        if name == "Burst" and mode == "candidate" and count == 4:
            print(
                docker(
                    "run",
                    "--rm",
                    *flags,
                    "--memory=5g",
                    "--memory-swap=5g",
                    "--pids-limit=128",
                    "-v",
                    volume + ":/data",
                    image,
                    "python",
                    "-c",
                    (root / "steady.py").read_text(),
                ).decode()
            )
    finally:
        if started:
            docker("rm", "-f", *started)
            if sockets:
                docker("volume", "rm", *sockets)
            if disposable:
                docker("volume", "rm", volume)
    if name in ("Restart", "Rollback", "Upgrade"):
        global deleted
        if name == "Restart":
            deleted = keys["Latest"]
            print(
                docker(
                    "run",
                    "--rm",
                    *flags,
                    "-v",
                    prefix + "-private:/run/converter-4",
                    "-v",
                    volume + ":/data:ro",
                    image,
                    "python",
                    "-c",
                    (root / "fallback.py").read_text(),
                ).decode()
            )
        if name == "Rollback":
            assert keys.pop("Latest") == deleted
        print(
            docker(
                "run",
                "--rm",
                *flags,
                "--tmpfs=/backup:size=64m,mode=700,uid=10001,gid=10001",
                "-v",
                prefix + "-private:/run/converter-4",
                "-v",
                volume + ":/data",
                image,
                "python",
                "-c",
                (root / "recovery.py").read_text(),
                name,
                emergency,
                deleted,
            ).decode()
        )


def recovery() -> None:
    try:
        phase("base", 1, "Legacy")
        phase("candidate", 1, "Latest")
        phase("candidate", 1, "Restart")
        phase("rollback", 1, "Rollback")
        phase("candidate", 1, "Upgrade")
    finally:
        docker("volume", "rm", prefix + "-data", prefix + "-private")


@contextlib.contextmanager
def attempt(label: str, failures: list[Exception]) -> Iterator[None]:
    """Isolate a run's resources and report every failure at the end."""
    global prefix, app
    prefix = "evidence-" + uuid.uuid4().hex[:10]
    app = prefix + "-app"
    try:
        yield
    except Exception as error:
        logging.getLogger(__name__).exception("failed %s", label)
        error.add_note(label)
        failures.append(error)
    else:
        print("passed", label)


if __name__ == "__main__":
    failures: list[Exception] = []
    with attempt("recovery", failures):
        recovery()
    for peers in [0, 1, 4]:
        for scenario in ("Load", "Burst"):
            modes = ["base", "candidate"]
            if peers and scenario == "Load":
                modes.append("retry")
            for mode in modes:
                with attempt(f"{mode} {peers} {scenario}", failures):
                    phase(mode, peers, scenario)
    if failures:
        raise ExceptionGroup("failed gallery evidence checks", failures)
