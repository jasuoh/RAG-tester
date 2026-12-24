"""Starts the tester without Docker on a fake project, for development and browser tests.

Run in backend/: uv run python ../scripts/dev_server.py [--port 4242] [--variant NAME]
"""

import argparse
import os
import subprocess
import sys
import tempfile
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4242)
    parser.add_argument("--variant", choices=variant_names())
    parser.add_argument("--project", type=Path, help="a real project")
    parser.add_argument("--data", type=Path, help="folder with 42's files")
    parser.add_argument("--slow", type=int, default=0, help="seconds make lint waits")
    args = parser.parse_args()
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
            "TESTER_PAGE": str(REPO / "frontend/dist"),
        }
        worker = subprocess.Popen([sys.executable, "-m", "rag_tester.worker.main"], env=env)
        try:
            server = [sys.executable, "-m", "uvicorn", "--factory", "rag_tester.api.main:from_env"]
            server += ["--port", str(args.port), "--log-level", "warning"]
            server += ["--timeout-graceful-shutdown", "2"]
            subprocess.run(server, env=env, check=False)
        except KeyboardInterrupt:
            pass
        finally:
            worker.terminate()
            worker.wait()


if __name__ == "__main__":
    main()
