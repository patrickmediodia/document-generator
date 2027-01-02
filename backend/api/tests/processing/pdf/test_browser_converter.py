"""Tests the browser stand-in's replies on a shared converter connection."""

import concurrent.futures
import io
import socket
import sys

import browser_converter
import converter_stand_in
import pytest

from app import png


def test_makes_pictures_of_the_asked_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the app accepts the picture that the stand-in sends."""
    with (
        converter_stand_in.Folders(1) as folders,
        concurrent.futures.ThreadPoolExecutor() as pool,
        socket.socket(socket.AF_UNIX) as listener,
    ):
        folder = folders.paths[0]
        listener.bind(str(folder / "converter.sock"))
        listener.listen()
        listener.settimeout(5)
        monkeypatch.setattr(sys, "argv", ["converter", str(folder), "pictures"])
        monkeypatch.setattr(
            sys, "stdin", io.TextIOWrapper(io.BytesIO(b"%PDF-"))
        )
        monkeypatch.setattr(browser_converter, "_CONNECT_SECONDS", 3.0)
        serving = pool.submit(browser_converter.main)
        app, _ = listener.accept()
        with app, app.makefile("rb") as replies:
            app.settimeout(5)
            assert replies.readline() == b"ready\n"
            app.sendall(b"picture 2 396 512\nPK")
            word, length = replies.readline().split()
            assert word == b"picture"
            assert png.valid(replies.read(int(length)), (396, 512))
            assert replies.readline() == b"ready\n"
        serving.result(timeout=5)


def test_picture_before_download(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checks that an immediate picture cannot trigger a stop or delay a PDF."""
    with (
        converter_stand_in.Folders(1) as folders,
        concurrent.futures.ThreadPoolExecutor() as pool,
        socket.socket(socket.AF_UNIX) as listener,
    ):
        folder = folders.paths[0]
        listener.bind(str(folder / "converter.sock"))
        listener.listen()
        listener.settimeout(5)
        monkeypatch.setattr(sys, "argv", ["converter", str(folder), "convert"])
        monkeypatch.setattr(
            sys, "stdin", io.TextIOWrapper(io.BytesIO(b"%PDF-"))
        )
        monkeypatch.setattr(browser_converter, "_CONNECT_SECONDS", 3.0)
        serving = pool.submit(browser_converter.main)
        app, _ = listener.accept()
        with app, app.makefile("rb") as replies:
            app.settimeout(5)
            assert replies.readline() == b"ready\n"
            app.sendall(b"picture 7 396 512\nstop\nPK")
            assert replies.readline() == b"failed\n"
            assert replies.readline() == b"ready\n"
            app.sendall(b"convert 2\nPK")
            assert replies.readline() == b"done 5\n"
            assert replies.read(5) == b"%PDF-"
            assert replies.readline() == b"ready\n"
        serving.result(timeout=5)
    assert capsys.readouterr().out.splitlines() == ["connected", "received"]


def test_keeps_a_pdf_back_while_held(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks that a browser test decides when its PDF is ready."""
    with (
        converter_stand_in.Folders(1) as folders,
        concurrent.futures.ThreadPoolExecutor() as pool,
        socket.socket(socket.AF_UNIX) as listener,
    ):
        folder = folders.paths[0]
        listener.bind(str(folder / "converter.sock"))
        listener.listen()
        listener.settimeout(5)
        monkeypatch.setattr(sys, "argv", ["converter", str(folder), "convert"])
        monkeypatch.setattr(
            sys, "stdin", io.TextIOWrapper(io.BytesIO(b"%PDF-"))
        )
        monkeypatch.setattr(browser_converter, "_CONNECT_SECONDS", 3.0)
        serving = pool.submit(browser_converter.main)
        app, _ = listener.accept()
        with app, app.makefile("rb") as replies:
            assert replies.readline() == b"ready\n"
            (folder / "hold").touch()
            picture_that_shows_the_hold = b"picture 2 396 512\nPK"
            app.sendall(picture_that_shows_the_hold + b"convert 2\nPK")
            assert replies.readline() == b"failed\n"
            assert replies.readline() == b"ready\n"
            app.settimeout(1)
            with pytest.raises(TimeoutError):
                app.recv(1, socket.MSG_PEEK)
            (folder / "hold").unlink()
            app.settimeout(5)
            assert replies.readline() == b"done 5\n"
            assert replies.read(5) == b"%PDF-"
            assert replies.readline() == b"ready\n"
        serving.result(timeout=5)
