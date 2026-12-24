import threading
import time
from collections.abc import Iterator

import pytest

from conftest import MakeContext
from rag_tester.core import engine
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.models import CheckResult, Event, Section, Status, Verdict


@pytest.fixture
def config(make_context: MakeContext) -> RunConfig:
    return make_context().config


def section(name: Section, calls: list[Section], status: Status = Status.PASS) -> engine.SectionFn:
    def run(ctx: RunContext) -> Iterator[CheckResult]:
        calls.append(name)
        yield ctx.result(f"{name}.a", "A", status)

    return run


def use(monkeypatch: pytest.MonkeyPatch, sections: dict[Section, engine.SectionFn]) -> None:
    monkeypatch.setattr(engine, "SECTIONS", sections)


def test_sections_run_in_order_and_are_reported(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Section] = []
    order = [Section.SETUP, Section.INDEX, Section.EDGE]
    use(monkeypatch, {name: section(name, calls) for name in reversed(order)})
    events: list[Event] = []
    assert engine.run_rehearsal(config, events.append) == Verdict.READY
    assert calls == order
    states = [(e.payload["section"], e.payload["state"]) for e in events if e.kind == "section"]
    assert states == [(s.value, state) for s in order for state in ("running", "finished")]
    assert [e.payload["id"] for e in events if e.kind == "check"] == [f"{s}.a" for s in order]


def test_sections_report_their_times(config: RunConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, {Section.SETUP: section(Section.SETUP, [])})
    events: list[Event] = []
    before = time.time()
    engine.run_rehearsal(config, events.append)
    started, finished = (e.payload for e in events if e.kind == "section")
    assert before <= float(str(started["at"])) <= float(str(finished["at"])) <= time.time()


@pytest.mark.parametrize("status", [Status.FAIL, Status.SKIPPED])
def test_without_an_index_nothing_else_runs(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch, status: Status
) -> None:
    def index(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result("index.run", "Index", status)

    calls: list[Section] = []
    use(monkeypatch, {Section.INDEX: index, Section.PUBLIC: section(Section.PUBLIC, calls)})
    events: list[Event] = []
    engine.run_rehearsal(config, events.append)
    checks = [e.payload for e in events if e.kind == "check"]
    assert [c["id"] for c in checks] == ["index.run", "public.not_run"]
    assert checks[1]["status"] == "skipped"
    assert "Index" in str(checks[1]["found"])
    assert calls == []


def test_unchosen_sections_do_not_run(config: RunConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Section] = []
    use(monkeypatch, {name: section(name, calls) for name in (Section.SETUP, Section.EDGE)})
    chosen = config.model_copy(update={"sections": [Section.SETUP]})
    engine.run_rehearsal(chosen, lambda event: None)
    assert calls == [Section.SETUP]


def test_our_own_bug_is_not_the_students_failure(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result("setup.a", "A", Status.PASS)
        raise ZeroDivisionError

    calls: list[Section] = []
    use(monkeypatch, {Section.SETUP: broken, Section.EDGE: section(Section.EDGE, calls)})
    events: list[Event] = []
    assert engine.run_rehearsal(config, events.append) == Verdict.INCOMPLETE
    error = next(e.payload for e in events if e.payload.get("id") == "setup.tester_error")
    assert error["status"] == "skipped" and "ZeroDivisionError" in str(error["output"])
    assert calls == [Section.EDGE]


@pytest.mark.parametrize("failed", ["setup.project", "setup.install"])
def test_nothing_else_runs_without_an_installed_project(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch, failed: str
) -> None:
    def setup(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result(failed, "A", Status.FAIL)

    calls: list[Section] = []
    use(monkeypatch, {Section.SETUP: setup, Section.EDGE: section(Section.EDGE, calls)})
    events: list[Event] = []
    assert engine.run_rehearsal(config, events.append) == Verdict.NOT_READY
    assert calls == []
    assert any(e.payload.get("id") == "edge.not_run" for e in events)


def test_finished_sections_are_not_repeated(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Section] = []
    use(monkeypatch, {name: section(name, calls) for name in (Section.INDEX, Section.EDGE)})
    failed = CheckResult(id="index.a", section=Section.INDEX, title="A", status=Status.FAIL)
    verdict = engine.run_rehearsal(config, lambda event: None, done={Section.INDEX: [failed]})
    assert calls == [Section.EDGE]
    assert verdict == Verdict.NOT_READY


def test_cancel_stops_before_the_next_section(
    config: RunConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    cancel = threading.Event()

    def cancelling(ctx: RunContext) -> Iterator[CheckResult]:
        yield ctx.result("setup.a", "A", Status.PASS)
        cancel.set()
        yield ctx.result("setup.b", "cut short by the cancel", Status.FAIL)

    calls: list[Section] = []
    use(monkeypatch, {Section.SETUP: cancelling, Section.EDGE: section(Section.EDGE, calls)})
    events: list[Event] = []
    with pytest.raises(engine.Cancelled):
        engine.run_rehearsal(config, events.append, cancel)
    assert calls == []
    assert [e.payload["id"] for e in events if e.kind == "check"] == ["setup.a"]
