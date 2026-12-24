"""Runs the sections of a rehearsal in order."""

import shutil
import threading
import time
import traceback
from collections.abc import Callable, Iterator, Mapping

from rag_tester.core.bonus import Form, Tried
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.models import CheckResult, Event, Section, Status, Verdict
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
BLOCKING = frozenset({Status.FAIL, Status.SKIPPED})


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

    for section in Section:
        if section not in SECTIONS or section not in config.sections or section in done:
            continue
        if cancel.is_set():
            raise Cancelled
        announce(section, "running")
        missing = next((r for r in results if r.id in NEEDED_BY_ALL and r.status in BLOCKING), None)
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
    return verdict(results)


def _guarded(ctx: RunContext, section: Section) -> Iterator[CheckResult]:
    """Turn a bug in the tester into a skipped check instead of a failed project."""
    try:
        yield from SECTIONS[section](ctx)
    except Exception:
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
        if ctx.data.corpus is None:
            return Tried(ok=False, problem="The vLLM 0.10.1 corpus was not found.")
        ctx.prepare_data("small")
        return try_bonus(ctx, config.bonus, form)
    except ProjectError as error:
        return Tried(ok=False, problem=str(error))
    finally:
        shutil.rmtree(config.work_dir, ignore_errors=True)
