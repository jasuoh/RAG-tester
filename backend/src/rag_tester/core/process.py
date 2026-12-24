"""Runs commands of a student project, whatever they do."""

import codecs
import contextlib
import os
import re
import select
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from pydantic import BaseModel

OUTPUT_LIMIT = 200_000
TRACEBACK = "Traceback (most recent call last)"
CUT = "\n\n[... output cut here ...]\n\n"
CRASH_CODES = frozenset(128 + number for number in (4, 6, 7, 8, 9, 11))
HIDDEN = ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT", "UV_PROJECT_ENVIRONMENT")
COLOURS = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
OVERWRITTEN = re.compile(r"[^\n]*\r(?!\n)")
KEPT_OPEN_S = 0.3


class CommandResult(BaseModel):
    """What a command did. `returncode` is None if it was stopped."""

    argv: list[str]
    returncode: int | None
    output: str
    duration_s: float
    timed_out: bool = False
    cancelled: bool = False
    traceback: bool = False

    @property
    def crashed(self) -> bool:
        code = self.returncode
        return code is not None and (code < 0 or code in CRASH_CODES)

    @property
    def clean(self) -> bool:
        return not (self.traceback or self.crashed or self.timed_out)


def ended(ran: CommandResult) -> str:
    """Say in words how a command ended badly."""
    if ran.timed_out:
        return "It was stopped because it took too long"
    if ran.traceback:
        return "It printed a traceback"
    if ran.crashed:
        return "It crashed"
    return f"It ended with exit code {ran.returncode}"


class _Output:
    """Collects output in bounded memory, keeping its start and end."""

    def __init__(self, cwd: Path) -> None:
        self._frame = f'File "{cwd}'
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._head = ""
        self._tail = ""
        self._cut = False
        self._recent = ""
        self._half = (OUTPUT_LIMIT - len(CUT)) // 2
        self.traceback = False
        self.own_frame = False

    def add(self, data: bytes, final: bool = False) -> str:
        text = self._decoder.decode(data, final)
        self._recent = (self._recent + text)[-(max(len(TRACEBACK), len(self._frame)) + len(text)) :]
        self.traceback = self.traceback or TRACEBACK in self._recent
        self.own_frame = self.own_frame or self._frame in self._recent
        room = self._half - len(self._head)
        self._head += text[:room]
        self._tail += text[room:]
        if len(self._tail) > self._half:
            self._tail = self._tail[-self._half :]
            self._cut = True
        return text

    def text(self) -> str:
        whole = self._head + (CUT if self._cut else "") + self._tail
        return OVERWRITTEN.sub("", COLOURS.sub("", whole)).replace("\r\n", "\n")


def student_env(cache_dir: Path) -> dict[str, str]:
    """Return an environment without our own Python, with caches shared between runs."""
    env = {key: value for key, value in os.environ.items() if key not in HIDDEN}
    env |= {
        "UV_CACHE_DIR": str(cache_dir / "uv"),
        "UV_PYTHON_INSTALL_DIR": str(cache_dir / "python"),
        "HF_HOME": str(cache_dir / "huggingface"),
        "PYTHONUNBUFFERED": "1",
        # Otherwise tables are cut to 80 columns and hide the paths.
        "COLUMNS": "1000",
    }
    return env


def kill_group(process: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)


def run_command(
    argv: Sequence[str],
    cwd: Path,
    timeout_s: float,
    env: Mapping[str, str],
    on_output: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
) -> CommandResult:
    """Run a command to its end, its time limit or a cancel, and kill what it started."""
    started = time.monotonic()
    output = _Output(cwd)
    timed_out = cancelled = False
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except (OSError, ValueError) as error:
        return CommandResult(
            argv=list(argv), returncode=127, output=f"{argv[0]}: {error}", duration_s=0.0
        )
    assert process.stdout is not None
    exited_at: float | None = None
    with process.stdout as pipe:
        try:
            while True:
                now = time.monotonic()
                if exited_at is None and process.poll() is not None:
                    exited_at = now
                # A child left in the background may hold the pipe open for ever.
                if exited_at is not None and now - exited_at > KEPT_OPEN_S:
                    break
                timed_out = exited_at is None and now - started > timeout_s
                cancelled = cancel is not None and cancel.is_set()
                if timed_out or cancelled:
                    break
                if select.select([pipe], [], [], 0.05)[0]:
                    data = os.read(pipe.fileno(), 65536)
                    if not data:
                        break
                    text = output.add(data)
                    if on_output is not None and text:
                        on_output(text)
            if not (timed_out or cancelled):
                try:
                    process.wait(max(0.0, started + timeout_s - time.monotonic()))
                except subprocess.TimeoutExpired:
                    timed_out = True
        finally:
            kill_group(process)
            process.wait()
    output.add(b"", final=True)
    stopped = timed_out or cancelled
    # vLLM's docs contain tracebacks too, and a search may print them. An unhandled
    # error never ends with 0, and one the project prints itself names its files.
    traceback = output.traceback and (process.returncode != 0 or output.own_frame)
    return CommandResult(
        argv=list(argv),
        returncode=None if stopped else process.returncode,
        output=output.text(),
        duration_s=(exited_at or time.monotonic()) - started,
        timed_out=timed_out,
        cancelled=cancelled,
        traceback=traceback,
    )
