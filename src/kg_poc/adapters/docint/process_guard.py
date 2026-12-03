"""Read guards: how a reader is run. A direct call for tests, or a child process with a time and CPU limit."""

from __future__ import annotations

import multiprocessing
import resource
import sys
from multiprocessing.connection import Connection
from pathlib import Path

from kg_poc.docint.model import ReadResult
from kg_poc.docint.ports import BlockReader


class ReadTimeoutError(Exception):
    """The reader did not finish inside its time limit and was stopped."""


class DirectGuard:
    """Runs the reader in this process. Simple and fast; a hostile file is not contained."""

    def run(self, reader: BlockReader, path: Path) -> ReadResult:
        """Run the reader on the file under this guard and return its result."""
        return reader.read(path)


def _child(
    conn: Connection, reader: BlockReader, path: Path, cpu_seconds: int, memory_bytes: int
) -> None:  # pragma: no cover
    """Run the reader in a child process with CPU and memory limits."""
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        conn.send(("ok", reader.read(path)))
    except BaseException as exc:  # noqa: BLE001 - the child must report every failure (even SystemExit) to the parent
        conn.send(("error", f"{exc.__class__.__name__}: {exc}"))
    finally:
        conn.close()


class ProcessGuard:
    """Runs the reader in a child process with a wall-clock limit, a CPU limit and (on Linux) a memory limit.

    A parser that hangs, runs away or crashes takes down only the child. The parent turns that into an error for the
    one file, and the batch carries on.
    """

    def __init__(self, timeout_s: float = 180.0, memory_mb: int = 2048) -> None:
        """Create the process guard."""
        self._timeout = timeout_s
        self._memory = memory_mb * 1024 * 1024

    def run(self, reader: BlockReader, path: Path) -> ReadResult:
        """Run the reader on the file under this guard and return its result."""
        context = multiprocessing.get_context("spawn")
        receive, send = context.Pipe(duplex=False)
        process = context.Process(
            target=_child, args=(send, reader, path, int(self._timeout) + 5, self._memory), daemon=True
        )
        process.start()
        send.close()
        try:
            if not receive.poll(self._timeout):
                process.terminate()
                raise ReadTimeoutError(f"reader '{reader.name}' did not finish in {self._timeout:g} seconds")
            try:
                status, payload = receive.recv()
            except EOFError:
                raise RuntimeError(
                    f"reader '{reader.name}' stopped without a result (crash or limit reached)"
                ) from None
        finally:
            process.join(timeout=5)
            if process.is_alive():  # pragma: no cover - terminate() above normally ends it
                process.kill()
            receive.close()
        if status != "ok":
            raise RuntimeError(str(payload))
        if not isinstance(payload, ReadResult):  # pragma: no cover - the child only sends a ReadResult
            raise TypeError("reader returned something that is not a ReadResult")
        return payload
