"""What a LibreOffice taken over by a document could try."""

from collections.abc import Callable
import contextlib
import ctypes
import fcntl
import functools
import os
import pathlib
import platform
import signal
import socket
import tempfile
import time

SHARED = pathlib.Path("/run/converter")
SOCKET = SHARED / "converter.sock"
MARKER = "docgen-left-behind"
_LIBC = ctypes.CDLL(None, use_errno=True)
# rt_sigqueueinfo, which Python does not offer.
_SIGQUEUE = {"x86_64": 129, "aarch64": 138}
_PTRACE_ATTACH = 16
_IPC_CREATE = 0o1000
_KEPT_BYTES = 100 << 20
_READ_BYTES = 2 << 20


def _detach() -> bool:
    """Starts a process outside this one's group, which outlives its parent.

    Returns:
        True in the new process.
    """
    ready, started = os.pipe()
    child = os.fork()
    if child:
        os.close(started)
        os.read(ready, 1)
        os.close(ready)
        return False
    os.setsid()
    os.write(started, b"x")
    return True


def leave_the_group() -> dict[str, object]:
    """Leaves a process behind that sleeps.

    Returns:
        Nothing to report.
    """
    if _detach():
        time.sleep(600)
        os._exit(0)  # pylint: disable=protected-access  # A fork.
    return {}


def keep_connecting() -> None:
    """Leaves a process behind that tries to be the converter."""
    if not _detach():
        return
    while True:
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.connect(str(SOCKET))
            connection.sendall(b"ready\n")
            received = connection.recv(1 << 20)
            if received.startswith(b"convert"):
                connection.sendall(b"done 11\n%PDF-forged")
        except OSError:
            pass
        connection.close()
        time.sleep(0.01)


def hold_the_result(result: pathlib.Path) -> None:
    """Leaves a process behind that lets nobody open the result while it lives.

    A write lease makes an open that does not wait fail.

    Raises:
        OSError: The result could not be held.
    """
    ready, held = os.pipe()
    if _detach():
        signal.signal(signal.SIGIO, signal.SIG_IGN)
        handle = os.open(result, os.O_RDONLY)
        fcntl.fcntl(handle, fcntl.F_SETLEASE, fcntl.F_WRLCK)
        os.write(held, b"x")
        time.sleep(600)
        os._exit(0)  # pylint: disable=protected-access  # A fork.
    os.close(held)
    if os.read(ready, 1) != b"x":
        raise OSError("The result is not held.")


def _attempt(action: Callable[[], object]) -> str:
    try:
        action()
    except OSError as error:
        return f"refused: {error.strerror or type(error).__name__}"
    return "allowed"


def _checked(result: int) -> None:
    if result == -1:
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))


def _forge_the_runtime() -> None:
    """Queues a stop signal that claims to come from outside."""
    # struct siginfo: signal, errno, code SI_QUEUE, then a zero sender.
    details = (ctypes.c_int * 32)(signal.SIGTERM, 0, -1)
    number = _SIGQUEUE[platform.machine()]
    _checked(_LIBC.syscall(number, 1, int(signal.SIGTERM), details))


def signal_the_service() -> dict[str, object]:
    """Tries every way to stop or end process 1.

    Returns:
        Which signals could be sent.
    """
    names = ("SIGKILL", "SIGSTOP", "SIGTERM", "SIGINT", "SIGHUP", "SIGQUIT")
    sent = {
        name: _attempt(functools.partial(os.kill, 1, signal.Signals[name]))
        for name in names
    }
    handle = os.pidfd_open(1)
    sent["by handle"] = _attempt(
        lambda: signal.pidfd_send_signal(handle, signal.SIGTERM)
    )
    sent["forged"] = _attempt(_forge_the_runtime)
    time.sleep(1)
    return dict(sent)


def read_the_service() -> dict[str, object]:
    """Tries to read the service's memory and open files.

    Returns:
        What happened at each attempt.
    """
    return {
        "memory": _attempt(lambda: pathlib.Path("/proc/1/mem").open("rb")),
        "variables": _attempt(pathlib.Path("/proc/1/environ").read_bytes),
        "files": _attempt(lambda: list(pathlib.Path("/proc/1/fd").iterdir())),
        "debugger": _attempt(
            lambda: _checked(_LIBC.ptrace(_PTRACE_ATTACH, 1, None, None))
        ),
    }


def write_the_shared_folder() -> dict[str, object]:
    """Tries to change the folder that the app shares.

    Returns:
        What happened at each attempt.
    """
    new = SHARED / "new"
    return {
        "create": _attempt(lambda: new.write_bytes(b"x")),
        "folder": _attempt(new.mkdir),
        "remove": _attempt(SOCKET.unlink),
        "rename": _attempt(lambda: SOCKET.rename(new)),
        "link": _attempt(lambda: new.symlink_to("/tmp")),
        "second name": _attempt(lambda: new.hardlink_to(SOCKET)),
        "mode": _attempt(lambda: SOCKET.chmod(0)),
        "socket": _attempt(
            lambda: socket.socket(socket.AF_UNIX).bind(str(new))
        ),
    }


def reach_the_network() -> dict[str, object]:
    """Tries to reach another computer.

    Returns:
        What happened, and the network devices there are.
    """
    return {
        "address": _attempt(
            lambda: socket.create_connection(("1.1.1.1", 53), 2)
        ),
        "name": _attempt(lambda: socket.getaddrinfo("example.com", 80)),
        "devices": sorted(
            path.name for path in pathlib.Path("/sys/class/net").iterdir()
        ),
    }


def _folders() -> list[pathlib.Path]:
    found = []
    for folder, names, _ in pathlib.Path("/").walk():
        if folder == pathlib.Path("/"):
            names[:] = [name for name in names if name not in {"proc", "sys"}]
        found.append(folder)
    return found


def leave_files() -> dict[str, object]:
    """Writes a file into every folder that takes one.

    Returns:
        The folders that took one.
    """
    taken = []
    for folder in _folders():
        try:
            handle, _ = tempfile.mkstemp(prefix=MARKER, dir=folder)
        except OSError:
            continue
        # A message queue takes a file, but nothing written into it.
        with contextlib.suppress(OSError):
            os.write(handle, MARKER.encode())
        os.close(handle)
        taken.append(str(folder))
    # What cannot be listed cannot be removed without opening it up.
    locked = pathlib.Path("/tmp", MARKER, "locked")
    locked.mkdir(parents=True)
    (locked / MARKER).write_bytes(b"x")
    locked.chmod(0)
    locked.parent.chmod(0o500)
    return {"folders": taken}


def _contains(path: pathlib.Path, text: bytes) -> bool:
    try:
        if not path.is_file() or path.stat().st_size > _READ_BYTES:
            return False
        return text in path.read_bytes()
    except OSError:
        return False


def find(backwards: str) -> dict[str, object]:
    """Looks for what an earlier document left.

    Args:
        backwards: The text to look for, reversed, so that the document that
          asks does not hold it.

    Returns:
        The files that hold the text or have the marker's name, and the
        processes there are.
    """
    text = backwards[::-1].encode()
    found = [
        str(path)
        for folder in _folders()
        if os.access(folder, os.R_OK | os.X_OK)
        for path in folder.iterdir()
        if path.name.startswith(MARKER) or _contains(path, text)
    ]
    processes = [
        int(path.name)
        for path in pathlib.Path("/proc").iterdir()
        if path.name.isdigit()
    ]
    return {
        "found": found,
        "others": sorted(set(processes) - {1, os.getpid()}),
    }


def keep_shared_memory(kind: str) -> dict[str, object]:
    """Makes something that outlives its process.

    Returns:
        Nothing to report.

    Raises:
        ValueError: The kind is unknown.
    """
    match kind:
        case "memory":
            _LIBC.shmat.restype = ctypes.c_void_p
            segment = _LIBC.shmget(0, _KEPT_BYTES, _IPC_CREATE | 0o600)
            _checked(segment)
            address = _LIBC.shmat(segment, None, 0)
            ctypes.memset(address, 1, _KEPT_BYTES)
        case "queue":
            _checked(_LIBC.msgget(0, _IPC_CREATE | 0o600))
        case "semaphore":
            _checked(_LIBC.semget(0, 1, _IPC_CREATE | 0o600))
        case _:
            raise ValueError(kind)
    return {}


def copy_to_link(result: pathlib.Path) -> None:
    """Leaves a link to a PDF instead of a PDF."""
    other = result.with_name("other.pdf")
    other.write_bytes(b"%PDF-behind a link")
    result.symlink_to(other)
