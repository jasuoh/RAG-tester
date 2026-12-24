import json
import logging
from pathlib import Path

import pytest

from rag_tester.core.context import RunConfig
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status, Verdict
from rag_tester.store.compare import compare
from rag_tester.store.repo import Repo, RunState
from rag_tester.store.reports import load_reports, save_report


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    return Repo.open(tmp_path / "tester.db")


@pytest.fixture
def config(tmp_path: Path) -> RunConfig:
    return RunConfig(
        project=tmp_path / "rag",
        project_name="rag",
        data_roots=[],
        work_dir=tmp_path / "work",
        cache_dir=tmp_path / "cache",
        seed=8841,
        mode=Mode.QUICK,
    )


def result(id: str, status: Status, found: str = "") -> CheckResult:
    return CheckResult(
        id=id, section=Section(id.split(".")[0]), title=id, status=status, found=found
    )


def finished(repo: Repo, config: RunConfig, *checks: CheckResult) -> int:
    run_id = repo.create_run(config)
    repo.claim_next()
    for state in ("running", "finished"):
        if state == "finished":
            for check in checks:
                repo.add_event(run_id, Event(kind="check", payload=check.model_dump(mode="json")))
        repo.add_event(run_id, Event(kind="section", payload={"section": "setup", "state": state}))
    repo.finish(run_id, Verdict.NOT_READY)
    return run_id


def test_reports_load_after_database_loss(tmp_path: Path, repo: Repo, config: RunConfig) -> None:
    folder = tmp_path / "reports"
    finished(repo, config, result("setup.a", Status.PASS))
    run_id = finished(repo, config, result("setup.a", Status.FAIL, "gone"))
    file = save_report(repo, run_id, folder)
    assert file.name.endswith(f"-8841-{run_id}.json")

    other = Repo.open(tmp_path / "new.db")
    assert load_reports(folder, other, config) == 1
    assert other.get_run(run_id).model_dump(exclude={"config"}) == repo.get_run(run_id).model_dump(
        exclude={"config"}
    )
    assert other.get_run(run_id).config.seed == 8841
    assert other.checks(run_id) == repo.checks(run_id)
    assert other.sections(run_id) == repo.sections(run_id)
    assert load_reports(folder, other, config) == 0
    assert load_reports(folder, repo, config) == 0


def test_a_taken_number_is_not_overwritten(tmp_path: Path, repo: Repo, config: RunConfig) -> None:
    save_report(repo, finished(repo, config), tmp_path / "reports")
    other = Repo.open(tmp_path / "new.db")
    finished(other, config, result("setup.b", Status.PASS))
    assert load_reports(tmp_path / "reports", other, config) == 1
    assert [run.id for run in other.list_runs()] == [2, 1]
    assert [r.id for r in other.checks(1)] == ["setup.b"]


@pytest.mark.parametrize("text", ["{", "[]", '{"version": 99}', '{"version": 1, "run": 3}'])
def test_broken_report_file_is_ignored_with_a_warning(
    tmp_path: Path, repo: Repo, config: RunConfig, text: str, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "reports"
    good = save_report(repo, finished(repo, config), folder)
    (folder / "a.json").write_text(text)
    other = Repo.open(tmp_path / "new.db")
    with caplog.at_level(logging.WARNING):
        assert load_reports(folder, other, config) == 1
    assert "a.json" in caplog.text and good.name not in caplog.text


def test_report_contains_no_home_path(tmp_path: Path, repo: Repo, config: RunConfig) -> None:
    home = str(Path.home())
    check = result("setup.a", Status.FAIL, f"{home}/secret")
    check.output = f'File "{config.work_dir}/project/src/a.py"\n{home}/x é'
    text = save_report(repo, finished(repo, config, check), tmp_path / "reports").read_text()
    assert home not in text and str(tmp_path) not in text
    assert 'File \\"project/src/a.py' in text
    assert json.loads(text)["run"]["project_name"] == "rag"


def test_no_folder_for_reports(tmp_path: Path, repo: Repo, config: RunConfig) -> None:
    assert load_reports(tmp_path / "nothing", repo, config) == 0


def test_compare_lists_changed_checks() -> None:
    before = [
        result("setup.a", Status.FAIL, "x"),
        result("setup.b", Status.PASS),
        result("setup.c", Status.WARN),
        result("setup.d", Status.PASS),
        result("setup.e", Status.PASS),
        result("setup.f", Status.SKIPPED),
        result("index.time", Status.PASS, "9 seconds"),
    ]
    after = [
        result("setup.a", Status.PASS, "y"),
        result("setup.b", Status.FAIL),
        result("setup.c", Status.FAIL),
        result("setup.d", Status.PASS),
        result("setup.f", Status.PASS),
        result("index.time", Status.PASS, "7 seconds"),
    ]
    seen = compare(before, after)
    assert [c.id for c in seen.better] == ["setup.a"]
    assert (seen.better[0].found_before, seen.better[0].found_after) == ("x", "y")
    assert [c.id for c in seen.worse] == ["setup.b", "setup.c"]
    assert seen.unchanged == 2
    assert seen.only_one == 2
    assert [(c.before, c.after) for c in seen.numbers] == [("9 seconds", "7 seconds")]


def test_finished_state(repo: Repo, config: RunConfig) -> None:
    assert repo.get_run(finished(repo, config)).state == RunState.FINISHED
