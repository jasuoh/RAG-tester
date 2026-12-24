"""Runs the sections of a rehearsal in order."""

import shutil
import threading
import time
import traceback
from collections.abc import Callable, Iterator, Mapping, Sequence

from rag_tester.core.bonus import Form, Tried
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.disk import DiskFull, is_disk_full
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status, Verdict
from rag_tester.core.process import ended
from rag_tester.core.verdict import verdict
from rag_tester.core.workspace import ProjectError
from rag_tester.sections.answers import answers
from rag_tester.sections.bonus import bonus, try_bonus
from rag_tester.sections.edge import edge
from rag_tester.sections.fuzz import fuzz
from rag_tester.sections.index import index
from rag_tester.sections.open_data import open_data
from rag_tester.sections.planted import planted
from rag_tester.sections.public import public
from rag_tester.sections.setup import setup

INSTALL_LIMIT_S = 1800
CHANGED = "Your project changed since then. Start a new rehearsal."

SectionFn = Callable[[RunContext], Iterator[CheckResult]]

SECTIONS: dict[Section, SectionFn] = {
    Section.SETUP: setup,
    Section.INDEX: index,
    Section.PUBLIC: public,
    Section.PLANTED: planted,
    Section.EDGE: edge,
    Section.ANSWERS: answers,
    Section.FUZZ: fuzz,
    Section.OPEN_DATA: open_data,
    Section.BONUS: bonus,
}
NEEDED_BY_ALL = frozenset({"setup.project", "setup.install", "index.run"})
QUICK = (Section.SETUP, Section.INDEX, Section.PUBLIC, Section.PLANTED, Section.EDGE)
NEEDS: dict[Section, tuple[Section, ...]] = {
    Section.INDEX: (Section.SETUP,),
    Section.PUBLIC: (Section.INDEX,),
    Section.PLANTED: (Section.INDEX,),
    Section.EDGE: (Section.SETUP,),
    Section.ANSWERS: (Section.PLANTED,),
    Section.FUZZ: (Section.SETUP,),
    Section.OPEN_DATA: (Section.PLANTED,),
    Section.BONUS: (Section.SETUP,),
}
OPTIONAL = frozenset({Section.OPEN_DATA, Section.BONUS})
BLOCKING = frozenset({Status.FAIL, Status.SKIPPED})


def plan_sections(mode: Mode, chosen: Sequence[Section] | None) -> list[Section]:
    """Return the chosen sections of a mode, or all, with everything they need."""
    offered = QUICK if mode == Mode.QUICK else tuple(Section)
    wanted = {section for section in chosen or offered if section in offered}
    queue = [*wanted]
    while queue:
        for needed in NEEDS.get(queue.pop(), ()):
            if needed not in wanted:
                wanted.add(needed)
                queue.append(needed)
    return [section for section in Section if section in wanted]


class Cancelled(Exception):
    """The student stopped the rehearsal."""


def run_rehearsal(
    config: RunConfig,
    emit: Callable[[Event], None],
    cancel: threading.Event | None = None,
    done: Mapping[Section, list[CheckResult]] | None = None,
) -> Verdict:
    """Run all chosen sections, reporting each result as soon as it exists."""
    cancel = cancel or threading.Event()
    done = done or {}
    ctx = RunContext(config, emit, cancel)
    results = [result for section in done.values() for result in section]

    def report(result: CheckResult) -> None:
        results.append(result)
        emit(Event(kind="check", payload=result.model_dump(mode="json")))

    def announce(section: Section, state: str) -> None:
        payload = {"section": section.value, "state": state, "at": time.time()}
        emit(Event(kind="section", payload={**payload}))

    missing = _missing(results)
    if Section.SETUP in done and missing is None:
        restore(ctx, done)
    for section in Section:
        if section not in SECTIONS or section not in config.sections or section in done:
            continue
        if cancel.is_set():
            raise Cancelled
        announce(section, "running")
        missing = _missing(results)
        if missing is not None:
            report(
                ctx.result(
                    f"{section}.not_run",
                    "Not run",
                    Status.SKIPPED,
                    mandatory=section != Section.BONUS,
                    found=f"This earlier step is needed first: {missing.title}",
                )
            )
        else:
            for result in _guarded(ctx, section):
                # A cancel kills the running command, which must not look like a failure.
                if cancel.is_set():
                    raise Cancelled
                report(result)
            if cancel.is_set():
                raise Cancelled
        announce(section, "finished")
    judged = verdict(results)
    everything = set(plan_sections(config.mode, None)) - OPTIONAL
    if judged == Verdict.READY and not everything <= set(config.sections):
        return Verdict.INCOMPLETE
    return judged


def _missing(results: Sequence[CheckResult]) -> CheckResult | None:
    """Return the failed step that everything else needs."""
    return next((r for r in results if r.id in NEEDED_BY_ALL and r.status in BLOCKING), None)


def restore(ctx: RunContext, done: Mapping[Section, list[CheckResult]]) -> None:
    """Prepare the project again after an interruption, without judging it again.

    The index is only rebuilt when a section asks for it.
    """
    details = {result.id: result.details for section in done.values() for result in section}
    ctx.create_workspace()
    if ctx.ws.commit != details.get("setup.project", {}).get("commit"):
        raise ProjectError(CHANGED)
    if not ctx.ensure_corpus():
        raise ProjectError("The vLLM 0.10.1 corpus is gone. Add it, then continue.")
    installed = ctx.run("uv", "sync", timeout_s=INSTALL_LIMIT_S)
    if ctx.cancel.is_set():
        raise Cancelled
    if installed.returncode != 0:
        raise ProjectError(f"uv sync worked before, but not this time: {ended(installed)}")
    ctx.prepare_data()
    seconds = details.get("index.time", {}).get("seconds")
    ctx.first_index_s = float(seconds) if isinstance(seconds, int | float) else None


def _guarded(ctx: RunContext, section: Section) -> Iterator[CheckResult]:
    """Turn a bug in the tester into a skipped check instead of a failed project."""
    try:
        yield from SECTIONS[section](ctx)
    except Exception as error:
        if is_disk_full(error):
            raise DiskFull from error
        yield ctx.result(
            f"{section}.tester_error",
            "The tester itself had a problem",
            Status.SKIPPED,
            mandatory=section != Section.BONUS,
            found="This is a bug in the tester, not in your project. Please report it.",
            output=traceback.format_exc(),
        )


def run_trial(config: RunConfig, form: Form) -> Tried:
    """Install the project and run one bonus command on the small corpus."""
    ctx = RunContext(config, lambda event: None)
    try:
        ctx.create_workspace()
        installed = ctx.run("uv", "sync", timeout_s=INSTALL_LIMIT_S)
        if installed.returncode != 0:
            return Tried(
                ok=False,
                command=installed.argv,
                output=installed.output,
                problem=f"uv sync failed: {ended(installed)}",
            )
        if not ctx.ensure_corpus():
            return Tried(ok=False, problem="The vLLM 0.10.1 corpus was not found.")
        ctx.prepare_data("small")
        return try_bonus(ctx, config.bonus, form)
    except ProjectError as error:
        return Tried(ok=False, problem=str(error))
    finally:
        shutil.rmtree(config.work_dir, ignore_errors=True)
