import signal
import subprocess
import time
from pathlib import Path

import pytest

from conftest import CACHE, MakeContext
from rag_tester.core.context import RunConfig
from rag_tester.core.models import Section, Verdict
from rag_tester.store.repo import Repo, RunState
from rag_tester.worker.main import work_once
from workers import start_worker, wait_for


@pytest.fixture
def config(make_context: MakeContext) -> RunConfig:
    return make_context().config.model_copy(update={"sections": [Section.SETUP]})


def test_worker_runs_a_rehearsal(tmp_path: Path, config: RunConfig) -> None:
    repo = Repo.open(tmp_path / "tester.db")
    assert not work_once(repo)
    run_id = repo.create_run(config)
    assert work_once(repo)
    run = repo.get_run(run_id)
    assert (run.state, run.verdict) == (RunState.FINISHED, Verdict.INCOMPLETE)
    assert run.commit is not None and len(run.commit) == 40
    assert len(repo.checks(run_id)) == 20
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


def test_report_is_saved_and_the_copy_deleted(tmp_path: Path, config: RunConfig) -> None:
    repo = Repo.open(tmp_path / "tester.db")
    repo.create_run(config)
    assert work_once(repo, tmp_path / "reports")
    assert len(list((tmp_path / "reports").glob("*.json"))) == 1
    assert not config.work_dir.exists()


def test_a_report_that_cannot_be_saved_changes_nothing(tmp_path: Path, config: RunConfig) -> None:
    repo = Repo.open(tmp_path / "tester.db")
    run_id = repo.create_run(config)
    (tmp_path / "reports").write_text("a file")
    assert work_once(repo, tmp_path / "reports")
    assert repo.get_run(run_id).state == RunState.FINISHED
