"""Start a server command in HTTP mode, wait until it answers, stop it afterwards."""

from __future__ import annotations

import shlex
import socket

# Subprocesses use argv lists only, never a shell.
import subprocess  # nosec B404
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager

from harness.wire import post

HOST = "127.0.0.1"
PATH = "/mcp"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


def _wait_ready(url: str, version: str, proc: subprocess.Popen[str], timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited early with code {proc.returncode}")
        try:
            if post(url, "server/discover", version=version, timeout=2.0).status == 200:
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"server did not answer server/discover within {timeout_s}s")


@contextmanager
def running_server(command: str, version: str, timeout_s: float = 30.0) -> Iterator[str]:
    """`command` may contain {port}. Yields the MCP URL. The server is stopped on exit."""
    port = free_port()
    argv = shlex.split(command.format(port=port))
    url = f"http://{HOST}:{port}{PATH}"
    with tempfile.TemporaryFile("w+") as errors:
        proc = subprocess.Popen(argv, text=True, stdout=subprocess.DEVNULL, stderr=errors)  # noqa: S603  # nosec B603
        try:
            try:
                _wait_ready(url, version, proc, timeout_s)
            except RuntimeError as exc:
                errors.seek(0)
                raise RuntimeError(f"{exc}\nserver stderr:\n{errors.read()[-2000:]}") from exc
            yield url
        finally:
            _stop(proc)


def _stop(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
