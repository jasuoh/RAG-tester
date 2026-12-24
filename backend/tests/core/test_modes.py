import errno
from collections.abc import Iterator
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from rag_tester.core import engine
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.disk import DiskFull, is_disk_full
from rag_tester.core.engine import plan_sections
from rag_tester.core.estimate import DEFAULT_S, expected_seconds
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status, Verdict
from rag_tester.core.process import CommandResult
from rag_tester.core.workspace import ProjectError
from rag_tester.planting.plant import plant
from rag_tester.sections.index import index
from rag_tester.sections.planted import planted

S = Section
QUICK_SECTIONS = [S.SETUP, S.INDEX, S.PUBLIC, S.PLANTED, S.EDGE]


def test_quick_sections() -> None:
    assert plan_sections(Mode.QUICK, None) == QUICK_SECTIONS
    assert plan_sections(Mode.FULL, None) == list(Section)


def test_needed_sections_are_added() -> None:
    chosen = plan_sections(Mode.FULL, [S.ANSWERS])
    assert chosen == [S.SETUP, S.INDEX, S.PLANTED, S.ANSWERS]
    assert plan_sections(Mode.QUICK, [S.EDGE]) == [S.SETUP, S.EDGE]


def test_quick_ignores_sections_only_full_has() -> None:
    assert plan_sections(Mode.QUICK, [S.EDGE, S.BONUS]) == [S.SETUP, S.EDGE]


def test_picked_sections_alone_are_never_ready(
    make_context: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    def passing(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result("setup.a", "A", Status.PASS)

    monkeypatch.setattr(engine, "SECTIONS", {S.SETUP: passing})
    config = make_context().config.model_copy(update={"sections": [S.SETUP]})
    assert engine.run_rehearsal(config, lambda event: None) == Verdict.INCOMPLETE


def full_indexes(context: RunContext, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record every index command that runs on the whole corpus."""
    found: list[str] = []
    real = context.cli

    def cli(command: str, *args: str, timeout_s: float = 60, timed: bool = False) -> CommandResult:
        if command == "index" and context.ws.active == "full":
            found.append(command)
        return real(command, *args, timeout_s=timeout_s, timed=timed)

    monkeypatch.setattr(context, "cli", cli)
    return found


def test_whole_corpus_indexed_at_most_twice(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = installed()
    seen = full_indexes(context, monkeypatch)
    by_id(index(context))
    by_id(planted(context))
    plant(context)
    assert len(seen) == 2


def test_a_model_download_uses_up_the_second_index(installed: MakeContext) -> None:
    context = installed()
    context.full_indexes = 2
    assert plant(context).where == "slice"


def test_facts_can_be_planted_without_an_earlier_index(installed: MakeContext) -> None:
    results = by_id(planted(installed()))
    assert results["planted.stale"].status == Status.PASS
    assert results["planted.exact"].status == Status.PASS


def interrupted(config: RunConfig, after: Section) -> tuple[dict[S, list[CheckResult]], str]:
    """Run up to one section and return what was finished and the facts."""
    done: dict[S, list[CheckResult]] = {}
    chosen = config.model_copy(update={"sections": list(S)[: list(S).index(after) + 1]})

    def emit(event: Event) -> None:
        if event.kind == "check":
            result = CheckResult.model_validate(event.payload)
            done.setdefault(result.section, []).append(result)

    engine.run_rehearsal(chosen, emit)
    facts = next(r.details["facts"] for r in done[S.PLANTED] if r.id == "planted.exact")
    return done, str(facts)


def test_continue_repeats_only_what_is_missing(make_context: MakeContext) -> None:
    config = make_context(mode=Mode.QUICK).config
    done, facts = interrupted(config, S.PLANTED)
    del done[S.PLANTED]
    config = config.model_copy(update={"sections": [S.SETUP, S.INDEX, S.PUBLIC, S.PLANTED]})
    events: list[Event] = []
    engine.run_rehearsal(config, events.append, done=done)
    checks = [e.payload for e in events if e.kind == "check"]
    assert {c["section"] for c in checks} == {"planted"}
    exact = next(c for c in checks if c["id"] == "planted.exact")
    assert str(exact["details"]["facts"]) == facts  # type: ignore[index, call-overload]


def done_setup(commit: str, seconds: float = 1) -> dict[S, list[CheckResult]]:
    project = CheckResult(
        id="setup.project",
        section=S.SETUP,
        title="A",
        status=Status.PASS,
        details={"commit": commit},
    )
    time = CheckResult(
        id="index.time",
        section=S.INDEX,
        title="A",
        status=Status.PASS,
        details={"seconds": seconds},
    )
    return {S.SETUP: [project], S.INDEX: [time]}


def test_continue_remembers_a_slow_index(make_context: MakeContext) -> None:
    context = make_context()
    context.create_workspace()
    engine.restore(context, done_setup(context.ws.commit, 400))
    assert context.first_index_s == 400
    assert plant(context).where == "slice"


def test_continue_refuses_a_changed_project(make_context: MakeContext) -> None:
    config = make_context().config
    with pytest.raises(ProjectError, match="changed"):
        engine.run_rehearsal(config, lambda event: None, done=done_setup("0" * 40))


def test_continue_needs_the_corpus(make_context: MakeContext) -> None:
    context = make_context()
    context.create_workspace()
    without = context.config.model_copy(update={"data_roots": []})
    with pytest.raises(ProjectError, match="vLLM"):
        engine.run_rehearsal(without, lambda event: None, done=done_setup(context.ws.commit))


@pytest.mark.parametrize("number", [errno.ENOSPC, errno.EDQUOT])
def test_full_disk_is_not_a_tester_bug(
    make_context: MakeContext, monkeypatch: pytest.MonkeyPatch, number: int
) -> None:
    def full(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result("setup.a", "A", Status.PASS)
        raise OSError(number, "full")

    monkeypatch.setattr(engine, "SECTIONS", {S.SETUP: full})
    with pytest.raises(DiskFull):
        engine.run_rehearsal(make_context().config, lambda event: None)


def test_full_disk_during_a_command_is_not_the_projects_fault(installed: MakeContext) -> None:
    context = installed()
    with pytest.raises(DiskFull):
        context.run("sh", "-c", "echo 'x: No space left on device'; exit 1", timeout_s=5)
    assert context.run("sh", "-c", "echo 'No space left on device'", timeout_s=5).returncode == 0


def test_database_errors_from_a_full_disk() -> None:
    assert is_disk_full(RuntimeError("(sqlite3.OperationalError) database or disk is full"))
    assert not is_disk_full(RuntimeError("database is locked"))


def test_expected_times_use_the_last_run() -> None:
    planned = [S.SETUP, S.INDEX]
    assert expected_seconds(planned, Mode.QUICK, {}) == {
        section: DEFAULT_S[Mode.QUICK][section] for section in planned
    }
    assert expected_seconds(planned, Mode.QUICK, {S.INDEX: 12.0})[S.INDEX] == 12.0


def test_default_times_keep_the_promise() -> None:
    assert sum(DEFAULT_S[Mode.QUICK].values()) <= 10 * 60
    assert sum(DEFAULT_S[Mode.FULL].values()) <= 35 * 60


def test_unknown_folder(tmp_path: Path) -> None:
    assert not is_disk_full(FileNotFoundError(errno.ENOENT, "x", str(tmp_path)))


def test_cancel_while_continuing_is_not_a_problem(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = installed()
    done = {S.SETUP: [context.result("setup.project", "A", Status.PASS)]}
    done[S.SETUP][0].details["commit"] = context.ws.commit

    def run(*argv: str, timeout_s: float, timed: bool = False) -> CommandResult:
        context.cancel.set()
        return CommandResult(
            argv=list(argv), returncode=None, output="", duration_s=1, cancelled=True
        )

    monkeypatch.setattr(context, "run", run)
    with pytest.raises(engine.Cancelled):
        engine.restore(context, done)
