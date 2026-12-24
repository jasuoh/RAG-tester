"""Starts real workers and waits for what they do."""

import os
import subprocess
import sys
import time
from pathlib import Path

from rag_tester.store.repo import Repo, RunState


def wait_for(repo: Repo, run_id: int, *states: RunState, timeout_s: float = 40) -> RunState:
    end = time.monotonic() + timeout_s
    while (state := repo.get_run(run_id).state) not in states:
        assert time.monotonic() < end, f"still {state}"
        time.sleep(0.05)
    return state


def start_worker(database: Path) -> subprocess.Popen[bytes]:
    env = {**os.environ, "TESTER_DATABASE": str(database)}
    return subprocess.Popen([sys.executable, "-m", "rag_tester.worker.main"], env=env)
