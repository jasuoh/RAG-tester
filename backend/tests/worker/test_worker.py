import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import CACHE, MakeContext
from rag_tester.core.context import RunConfig
from rag_tester.core.models import Section, Verdict
from rag_tester.store.repo import Repo, RunState
from rag_tester.worker.main import work_once


@pytest.fixture
def config(make_context: MakeContext) -> RunConfig:
    return make_context().config.model_copy(update={"sections": [Section.SETUP]})


def wait_for(repo: Repo, run_id: int, *states: RunState, timeout_s: float = 40) -> RunState:
    end = time.monotonic() + timeout_s
    while (state := repo.get_run(run_id).state) not in states:
        assert time.monotonic() < end, f"still {state}"
        time.sleep(0.05)
    return state


def start_worker(database: Path) -> subprocess.Popen[bytes]:
    env = {**os.environ, "TESTER_DATABASE": str(database)}
    return subprocess.Popen([sys.executable, "-m", "rag_tester.worker.main"], env=env)


def test_worker_runs_a_rehearsal(tmp_path: Path, config: RunConfig) -> None:
    repo = Repo.open(tmp_path / "tester.db")
    assert not work_once(repo)
    run_id = repo.create_run(config)
    assert work_once(repo)
    run = repo.get_run(run_id)
    assert (run.state, run.verdict) == (RunState.FINISHED, Verdict.READY)
    assert run.commit is not None and len(run.commit) == 40
    assert len(repo.checks(run_id)) == 16
    assert CACHE.is_dir()


def slow_project(config: RunConfig) -> RunConfig:
    """Make `make lint` hang, so there is time to interrupt it."""
    makefile = config.project / "Makefile"
    makefile.write_text(makefile.read_text().replace("\tuv run flake8 .", "\tsleep 60"))
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run([*git, "commit", "-qam", "Slow"], cwd=config.project, check=True)
    return config


def test_results_survive_a_killed_worker(tmp_path: Path, config: RunConfig) -> None:
    database = tmp_path / "tester.db"
    repo = Repo.open(database)
    run_id = repo.create_run(slow_project(config))
    worker = start_worker(database)
    try:
        end = time.monotonic() + 40
        while not any(r.id == "setup.install" for r in repo.checks(run_id)):
            assert time.monotonic() < end
            time.sleep(0.1)
    finally:
        worker.send_signal(signal.SIGKILL)
        worker.wait()
    second = start_worker(database)
    try:
        wait_for(repo, run_id, RunState.INTERRUPTED)
    finally:
        second.terminate()
        second.wait()
    assert any(r.id == "setup.install" for r in repo.checks(run_id))


def test_cancel_from_another_process(tmp_path: Path, config: RunConfig) -> None:
    database = tmp_path / "tester.db"
    repo = Repo.open(database)
    run_id = repo.create_run(slow_project(config))
    worker = start_worker(database)
    try:
        wait_for(repo, run_id, RunState.RUNNING)
        time.sleep(1)
        repo.request_cancel(run_id)
        wait_for(repo, run_id, RunState.CANCELLED, timeout_s=5)
    finally:
        worker.terminate()
        worker.wait()
