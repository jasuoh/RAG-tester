import errno
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import CACHE, MakeContext
from rag_tester.api.main import Settings
from rag_tester.core.context import RunConfig
from rag_tester.core.models import Mode, Section, Status
from rag_tester.store.repo import Repo, RunState
from rag_tester.worker import main as worker
from workers import start_worker, wait_for

SECTIONS = [Section.SETUP, Section.INDEX, Section.PUBLIC, Section.PLANTED, Section.EDGE]


@pytest.fixture
def config(make_context: MakeContext) -> RunConfig:
    made = make_context(mode=Mode.QUICK).config
    return made.model_copy(update={"sections": SECTIONS})


def test_continue_keeps_seed_and_results_after_a_wipe(tmp_path: Path, config: RunConfig) -> None:
    database = tmp_path / "tester.db"
    repo = Repo.open(database)
    run_id = repo.create_run(config)
    first = start_worker(database)
    end = time.monotonic() + 90
    while not any(r.section == Section.EDGE for r in repo.checks(run_id)):
        assert time.monotonic() < end
        time.sleep(0.05)
    first.send_signal(signal.SIGKILL)
    first.wait()
    repo.mark_running_as_interrupted()
    before = [r for r in repo.checks(run_id) if r.section != Section.EDGE]
    shutil.rmtree(config.work_dir)  # What cleaning goinfre does.

    repo.requeue(run_id)
    second = start_worker(database)
    try:
        wait_for(repo, run_id, RunState.FINISHED, timeout_s=90)
    finally:
        second.terminate()
        second.wait()
    checks = repo.checks(run_id)
    assert checks[: len(before)] == before
    edge = [r for r in checks if r.section == Section.EDGE]
    assert len(edge) == len({r.id for r in edge}) > 5
    assert not [r.found for r in edge if r.status == Status.FAIL]
    assert repo.get_run(run_id).config.seed == config.seed


def test_disk_full_interrupts_with_reason(
    tmp_path: Path, config: RunConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> None:
        config.work_dir.mkdir()
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(worker, "run_rehearsal", full)
    repo = Repo.open(tmp_path / "tester.db")
    run_id = repo.create_run(config)
    assert worker.work_once(repo)
    run = repo.get_run(run_id)
    assert run.state == RunState.INTERRUPTED
    assert run.reason is not None and "disk is full" in run.reason and "GB" in run.reason
    assert not config.work_dir.exists(), "this space is needed to go on"


def commit(project: Path) -> None:
    (project / "new.txt").write_text("x")
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run([*git, "commit", "-qm", "Change"], cwd=project, check=True)


def test_new_commit_since_interruption(client: TestClient, repo: Repo, settings: Settings) -> None:
    (settings.storage / "cache").symlink_to(CACHE)
    run_id = client.post("/api/runs", json={"mode": "quick", "sections": ["setup"]}).json()["id"]
    assert worker.work_once(repo)
    with repo._session() as session:
        repo._row(session, run_id).state = RunState.INTERRUPTED
    commit(settings.project)
    refused = client.post(f"/api/runs/{run_id}/continue")
    assert refused.status_code == 409
    assert "changed" in refused.json()["detail"] and "new rehearsal" in refused.json()["detail"]


def test_unknown_run_explains_a_cleaned_pc(client: TestClient) -> None:
    detail = client.get("/api/runs/77").json()["detail"]
    assert "cleaned" in detail
