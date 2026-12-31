"""Synchronize downloads at the converter boundary and trace actual dispatch."""

import asyncio
import collections
import pathlib
import socket
import sys
import time
import uuid

import uvicorn
from app import errors
from app.processing import limited_process
from app.processing.pdf import converters, wire

mode, count = sys.argv[1:]
epoch = time.monotonic()
children = []
peak = 0
labels = {}
group = asyncio.Event()
go = asyncio.Event()
send = wire.send_document
stop = wire.send_stop
ready = wire.read_ready
start = limited_process._start
convert = converters.Converters.convert
attempts = 0


def event(kind: str, value: int = 0) -> None:
    print("TRACE", round((time.monotonic() - epoch) * 1000, 2), kind, value)


async def track(
    command: tuple[str, ...], directory: pathlib.Path
) -> asyncio.subprocess.Process:
    global peak
    child = await start(command, directory)
    children.append((command[-1], child))
    peak = max(peak, sum(p.returncode is None for _, p in children))
    return child


async def download(
    self: converters.Converters, key: uuid.UUID, document: bytes
) -> bytes:
    label = len(labels) + 1
    labels[id(document)] = label
    event("filled", label)
    if len(labels) == 3:
        group.set()
    await asyncio.wait_for(group.wait(), 15)
    if mode != "base":
        await asyncio.wait_for(go.wait(), 10)
    event("queue", label)
    result = await convert(self, key, document)
    event("done", label)
    return result


async def transmit(connection: socket.socket, document: bytes) -> None:
    label = labels.get(id(document), 0)
    event("send", label)
    await send(connection, document)
    if not label:
        event("blank", connection.fileno())
        asyncio.get_running_loop().call_later(0.08, go.set)


async def reclaim(connection: socket.socket) -> None:
    await stop(connection)
    event("stop", connection.fileno())


async def release(connection: socket.socket) -> None:
    await ready(connection)
    event("ready", connection.fileno())


if mode != "base":
    prepare = converters.Converters.prepare

    async def background(
        self: converters.Converters, key: uuid.UUID, blank: bytes
    ) -> bytes | None:
        global attempts
        attempts += 1
        if mode == "retry" and attempts == 1:
            event("refused")
            raise errors.RefusedError(*converters.FAILED)
        event("preparing")
        pathlib.Path("/data/probe").touch()
        await asyncio.wait_for(group.wait(), 15)
        result = await prepare(self, key, blank)
        event("released", int(result is not None))
        return result

    converters.Converters.prepare = background

limited_process._start = track
wire.send_document = transmit
wire.read_ready = release
wire.send_stop = reclaim
converters.Converters.convert = download
uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=8000,
    access_log=False,
    limit_concurrency=400,
)
for name, total in collections.Counter(cmd for cmd, _ in children).items():
    event(name, total)
event("peak", peak)
event("alive", sum(p.returncode is None for _, p in children))
