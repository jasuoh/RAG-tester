import shutil
import threading
from pathlib import Path

import pytest

from rag_tester.core.context import RunConfig
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status, Verdict
from rag_tester.store.repo import Repo, RunState, StateError, StorageGone


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    return Repo.open(tmp_path / "tester.db")


@pytest.fixture
def config(tmp_path: Path) -> RunConfig:
    return RunConfig(
        project=tmp_path,
        data_roots=[],
        work_dir=tmp_path / "work",
        cache_dir=tmp_path / "cache",
        seed=8841,
        mode=Mode.QUICK,
    )


def check(id: str, status: Status = Status.PASS) -> Event:
    section = Section(id.split(".")[0])
    result = CheckResult(id=id, section=section, title="A", status=status)
    return Event(kind="check", payload=result.model_dump(mode="json"))


def section(name: Section, state: str) -> Event:
    return Event(kind="section", payload={"section": name.value, "state": state})


def test_run_goes_through_the_queue(repo: Repo, config: RunConfig) -> None:
    run_id = repo.create_run(config)
    assert repo.get_run(run_id).state == RunState.QUEUED
    run = repo.claim_next()
    assert run is not None
    assert (run.id, run.state, run.config.seed) == (run_id, RunState.RUNNING, 8841)
    repo.finish(run_id, Verdict.READY)
    finished = repo.get_run(run_id)
    assert (finished.state, finished.verdict) == (RunState.FINISHED, Verdict.READY)
    assert repo.claim_next() is None


def test_only_one_run_at_a_time(repo: Repo, config: RunConfig) -> None:
    repo.create_run(config)
    with pytest.raises(StateError):
        repo.create_run(config)
    repo.claim_next()
    with pytest.raises(StateError):
        repo.create_run(config)


def test_one_run_is_claimed_once(tmp_path: Path, repo: Repo, config: RunConfig) -> None:
    repo.create_run(config)
    claimed: list[object] = []
    start = threading.Barrier(4)

    def claim() -> None:
        other = Repo.open(tmp_path / "tester.db")
        start.wait()
        claimed.append(other.claim_next())

    threads = [threading.Thread(target=claim) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len([run for run in claimed if run is not None]) == 1
    assert len(claimed) == 4


def test_events_are_numbered_and_resumable(repo: Repo, config: RunConfig) -> None:
    run_id = repo.create_run(config)
    first = repo.add_event(run_id, section(Section.SETUP, "running"))
    second = repo.add_event(run_id, check("setup.a"))
    assert second > first
    assert [e.id for e in repo.events_after(run_id, first)] == [second]


def test_only_finished_sections_count_as_done(repo: Repo, config: RunConfig) -> None:
    run_id = repo.create_run(config)
    for event in (
        section(Section.SETUP, "running"),
        check("setup.a"),
        check("setup.b", Status.WARN),
        section(Section.SETUP, "finished"),
        section(Section.INDEX, "running"),
        check("index.a"),
    ):
        repo.add_event(run_id, event)
    done = repo.finished_sections(run_id)
    assert {name: [r.id for r in results] for name, results in done.items()} == {
        Section.SETUP: ["setup.a", "setup.b"]
    }
    assert [r.id for r in repo.checks(run_id)] == ["setup.a", "setup.b", "index.a"]


def test_continue_drops_the_unfinished_section(repo: Repo, config: RunConfig) -> None:
    run_id = repo.create_run(config)
    repo.claim_next()
    repo.add_event(run_id, section(Section.INDEX, "running"))
    repo.add_event(run_id, check("index.a"))
    with pytest.raises(StateError):
        repo.requeue(run_id)
    repo.mark_running_as_interrupted()
    assert repo.get_run(run_id).state == RunState.INTERRUPTED
    assert repo.get_run(run_id).reason
    repo.requeue(run_id)
    assert repo.checks(run_id) == []
    run = repo.claim_next()
    assert run is not None and run.config.seed == 8841


def test_cancel(repo: Repo, config: RunConfig) -> None:
    run_id = repo.create_run(config)
    repo.request_cancel(run_id)
    assert repo.get_run(run_id).state == RunState.CANCELLED
    second = repo.create_run(config)
    repo.claim_next()
    assert not repo.cancel_requested(second)
    repo.request_cancel(second)
    assert repo.cancel_requested(second)
    assert repo.get_run(second).state == RunState.RUNNING


def test_unknown_run(repo: Repo) -> None:
    with pytest.raises(KeyError):
        repo.get_run(99)


def test_last_times_come_from_the_same_project_and_mode(repo: Repo, config: RunConfig) -> None:
    assert repo.last_durations(config) == {}
    run_id = repo.create_run(config)
    repo.claim_next()
    for name in (Section.SETUP, Section.EDGE):
        repo.add_event(run_id, section(name, "running"))
        repo.add_event(run_id, check(f"{name}.{'not_run' if name == Section.EDGE else 'a'}"))
        repo.add_event(run_id, section(name, "finished"))
    assert repo.last_durations(config) == {}
    repo.finish(run_id, Verdict.READY)
    assert set(repo.last_durations(config)) == {Section.SETUP}
    assert repo.last_durations(config.model_copy(update={"mode": Mode.FULL})) == {}
    assert repo.last_durations(config.model_copy(update={"project_name": "other"})) == {}


def test_deleted_storage_is_named(tmp_path: Path, config: RunConfig) -> None:
    """42 PCs clean goinfre while the tester runs. SQLite would go on with the old file."""
    file = tmp_path / "database/tester.db"
    repo = Repo.open(file)
    repo.create_run(config)
    shutil.rmtree(file.parent)
    with pytest.raises(StorageGone, match="make run"):
        repo.list_runs()
    Repo.open(file)
    with pytest.raises(StorageGone):
        repo.list_runs()
