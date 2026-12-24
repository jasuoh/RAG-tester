"""Starts the tester without Docker on a fake project, for development and browser tests.

Run in backend/: uv run python ../scripts/dev_server.py [--port 4242] [--variant NAME]
"""

import argparse
import os
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

REPO = Path(__file__).parents[1]
sys.path.insert(0, str(REPO / "backend/tests"))

from fixtures import make_data, make_student, variant_names  # noqa: E402


def slow_down(student: Path, seconds: int) -> None:
    """Make the fake project slow enough to watch it on the live page."""
    makefile = student / "Makefile"
    makefile.write_text(makefile.read_text().replace("lint:\n", f"lint:\n\tsleep {seconds}\n"))
    author = ["-c", "user.name=student", "-c", "user.email=student@example.com"]
    subprocess.run(["git", *author, "commit", "-qam", "Slow down"], cwd=student, check=True)


class Worker(threading.Thread):
    """Starts the worker again whenever it ends, like Docker does."""

    def __init__(self, env: dict[str, str], pid_file: Path | None) -> None:
        super().__init__(daemon=True)
        self._env = env
        self._pid_file = pid_file
        self._stopping = threading.Event()
        self._process: subprocess.Popen[bytes] | None = None

    def run(self) -> None:
        command = [sys.executable, "-m", "rag_tester.worker.main"]
        while not self._stopping.is_set():
            self._process = subprocess.Popen(command, env=self._env)
            if self._pid_file:
                self._pid_file.write_text(str(self._process.pid))
            self._process.wait()

    def stop(self) -> None:
        self._stopping.set()
        if self._process:
            self._process.terminate()
        self.join()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4242)
    parser.add_argument("--variant", choices=variant_names())
    parser.add_argument("--project", type=Path, help="a real project")
    parser.add_argument("--data", type=Path, help="folder with 42's files")
    parser.add_argument("--slow", type=int, default=0, help="seconds make lint waits")
    parser.add_argument("--pid-file", type=Path, help="where to write the worker's process id")
    args = parser.parse_args()
    # Otherwise the servers started below would stay behind.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    with tempfile.TemporaryDirectory() as name:
        base = Path(name)
        storage = base / "storage"
        make_data(base / "files")
        cache = Path.home() / ".cache/rag-tester-tests"
        cache.mkdir(parents=True, exist_ok=True)
        storage.mkdir()
        (storage / "cache").symlink_to(cache)
        student = args.project or make_student(base / "student", args.variant)
        if args.slow:
            slow_down(student, args.slow)
        env = os.environ | {
            "TESTER_PROJECT": str(student),
            "TESTER_PROJECT_NAME": args.project.name if args.project else "42-rag",
            "TESTER_DATA": str(args.data or base / "files"),
            "TESTER_STORAGE": str(storage),
            "TESTER_DATABASE": str(storage / "database/tester.db"),
            "TESTER_REPORTS": str(base / "reports"),
            "TESTER_PAGE": str(REPO / "frontend/dist"),
        }
        worker = Worker(env, args.pid_file)
        worker.start()
        try:
            server = [sys.executable, "-m", "uvicorn", "--factory", "rag_tester.api.main:from_env"]
            server += ["--port", str(args.port), "--log-level", "warning"]
            server += ["--timeout-graceful-shutdown", "2"]
            subprocess.run(server, env=env, check=False)
        except KeyboardInterrupt:
            pass
        finally:
            worker.stop()


if __name__ == "__main__":
    main()
