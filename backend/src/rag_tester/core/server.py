"""Runs the project's HTTP API and talks to it."""

import http.client
import json
import socket
import subprocess
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import TracebackType
from typing import Any

from pydantic import BaseModel

from rag_tester.core.process import kill_group

OUTPUT_CHARS = 20_000


class ServerError(Exception):
    """The server did not do what it should. The message is for the student."""


class Reply(BaseModel):
    status: int
    text: str


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


class StudentServer:
    """A server that is always stopped at the end of the `with` block."""

    def __init__(self, argv: Sequence[str], cwd: Path, env: Mapping[str, str], port: int) -> None:
        self.argv = list(argv)
        self.port = port
        self._log = tempfile.TemporaryFile()  # noqa: SIM115
        self._process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=self._log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def __enter__(self) -> "StudentServer":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        kill_group(self._process)
        self._process.wait()
        self._log.close()

    @property
    def output(self) -> str:
        """What the server printed so far."""
        self._log.seek(0)
        return self._log.read().decode("utf-8", "replace")[-OUTPUT_CHARS:]

    @property
    def alive(self) -> bool:
        return self._process.poll() is None

    def wait_until_ready(self, limit_s: float) -> None:
        end = time.monotonic() + limit_s
        while time.monotonic() < end:
            if not self.alive:
                raise ServerError(f"It ended with exit code {self._process.returncode}")
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=1):
                    return
            except OSError:
                time.sleep(0.1)
        raise ServerError(f"Nothing listened on port {self.port} after {limit_s:.0f} seconds")

    def post(self, path: str, body: Any, limit_s: float) -> Reply:
        """Send JSON, or bytes as they are."""
        content = body if isinstance(body, bytes) else json.dumps(body).encode()
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=limit_s)
        try:
            connection.request("POST", path, content, {"Content-Type": "application/json"})
            response = connection.getresponse()
            return Reply(status=response.status, text=response.read().decode("utf-8", "replace"))
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise ServerError(f"POST {path} got no answer: {error}") from error
        finally:
            connection.close()
