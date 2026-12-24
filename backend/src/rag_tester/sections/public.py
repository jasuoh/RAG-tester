"""Searches 42's public questions and measures recall, like the defense does."""

import re
import shutil
from collections.abc import Iterator
from pathlib import Path

from pydantic import BaseModel, JsonValue

from rag_tester.core.context import RunContext
from rag_tester.core.indexing import ensure_indexed
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import ended
from rag_tester.core.recall import Source, found_share, recall_at_k, recall_status, time_status
from rag_tester.core.schemas import Dataset, load_dataset
from rag_tester.core.search import SearchRun, search_dataset, search_questions
from rag_tester.sections.index import pc_load

K = 10
DEEP_K = 50
WARN_AFTER_S = 90
FAIL_AFTER_S = 180
TIMED_QUESTIONS = 200
SHOWN_PROBLEMS = 20
# Our figure and another one may differ by rounding, but not by a whole question.
SAME = 0.006
BARS = {"docs": 0.80, "code": 0.50}
RECALL_AT_5 = re.compile(r"recall\s*@\s*5\b\D{0,8}?(\d+(?:\.\d+)?)\s*(%?)", re.IGNORECASE)


class Searched(BaseModel):
    """One public dataset and what the project found for it."""

    kind: str
    dataset: Dataset
    answers: Path
    run: SearchRun

    @property
    def recall(self) -> float:
        return recall_at_k(self.run.results, self.dataset.truth, 5)


def reported_recall(output: str) -> float | None:
    """Read recall@5 from the output of a program."""
    match = RECALL_AT_5.search(output)
    if match is None:
        return None
    value = float(match[1])
    return value / 100 if match[2] or value > 1 else value


def public(ctx: RunContext) -> Iterator[CheckResult]:
    searched: list[Searched] = []
    ensure_indexed(ctx)
    for kind in BARS:
        answers = getattr(ctx.data, f"{kind}_answered")
        if answers is None or getattr(ctx.data, f"{kind}_unanswered") is None:
            continue
        name = f"dataset_{kind}_public.json"
        folder = ctx.ws.data / "datasets"
        dataset = load_dataset(folder / "AnsweredQuestions" / name)
        run = search_dataset(
            ctx,
            folder / "UnansweredQuestions" / name,
            dataset.questions,
            K,
            timed=True,
            timeout_s=2 * FAIL_AFTER_S,
        )
        answers = (folder / "AnsweredQuestions" / name).relative_to(ctx.ws.root)
        searched.append(Searched(kind=kind, dataset=dataset, answers=answers, run=run))

    if searched:
        yield _format(ctx, searched)
        yield _time(ctx, searched)
    for kind, bar in BARS.items():
        item = next((item for item in searched if item.kind == kind), None)
        yield _recall(ctx, kind, bar, item)
    if searched:
        yield _evaluate(ctx, searched)
        yield _moulinette(ctx, searched)


def _format(ctx: RunContext, searched: list[Searched]) -> CheckResult:
    problems: list[str] = []
    shown = searched[0].run
    for item in searched:
        ran = item.run.ran
        if ran.returncode != 0 or not ran.clean:
            problems.append(f"{ended(ran)} on the {item.kind} questions")
        problems += item.run.problems
        if problems and not (shown.problems or shown.ran.returncode != 0):
            shown = item.run
    more = f" and {len(problems) - 1} more problems" if len(problems) > 1 else ""
    return ctx.result(
        "public.format",
        "Search results have the right format",
        Status.FAIL if problems else Status.PASS,
        ran=shown.ran,
        subject_ref="VI.2",
        expected="Every question once, at most k sources, real files under data/raw/, "
        "and ranges of 1 to 2000 characters",
        found=f"{problems[0]}{more}" if problems else "All results are valid",
        details={"problems": [*problems[:SHOWN_PROBLEMS]]},
    )


def _time(ctx: RunContext, searched: list[Searched]) -> CheckResult:
    questions = sum(len(item.dataset.rag_questions) for item in searched)
    seconds = sum(item.run.ran.duration_s for item in searched)
    scaled = seconds * TIMED_QUESTIONS / max(questions, 1)
    return ctx.result(
        "public.time",
        "Searching is fast enough",
        time_status(round(scaled, 6), WARN_AFTER_S, FAIL_AFTER_S),
        subject_ref="VII.1.2",
        expected="At most 90 seconds for 200 questions. We fail it after 180, "
        "since the time depends on the PC",
        found=f"{seconds:.1f} seconds for {questions} questions, "
        f"which is {scaled:.0f} seconds for 200",
        duration_s=seconds,
        details={"seconds": round(seconds, 1), "questions": questions, "load": pc_load()},
    )


def _recall(ctx: RunContext, kind: str, bar: float, item: Searched | None) -> CheckResult:
    id = f"public.recall_{kind}"
    title = f"Recall@5 on {'docs' if kind == 'docs' else 'code'} questions"
    expected = f"At least {bar:.0%}"
    if item is None:
        return ctx.result(
            id,
            title,
            Status.SKIPPED,
            subject_ref="VII.1.1",
            expected=expected,
            found=f"dataset_{kind}_public.json was not found, with and without answers.",
        )
    truth = item.dataset.truth
    recalls: dict[str, JsonValue] = {
        str(k): round(recall_at_k(item.run.results, truth, k), 4) for k in (1, 3, 5, 10)
    }
    return ctx.result(
        id,
        title,
        recall_status(item.recall, bar),
        ran=item.run.ran,
        subject_ref="VII.1.1",
        expected=expected,
        found=f"{item.recall:.1%}",
        details={"recall": recalls, "bar": bar, "misses": _misses(ctx, item)},
    )


def _misses(ctx: RunContext, item: Searched) -> list[JsonValue]:
    """Search missed questions once more, much deeper, to say why they were missed."""
    truth = item.dataset.truth
    missed = {
        id: item.dataset.questions[id]
        for id, right in truth.items()
        if found_share(item.run.results.get(id, [])[:5], right) < 1
    }
    if not missed or not item.run.usable:
        return []
    deep = search_questions(ctx, missed, DEEP_K)
    return [
        {
            "question": question,
            "expected": truth[id][0].model_dump(),
            **(_reason(deep.results.get(id, []), truth[id]) if deep.usable else {}),
        }
        for id, question in missed.items()
    ]


def _reason(results: list[Source], right: list[Source]) -> dict[str, JsonValue]:
    """Explain a miss from the best 50 results."""
    for rank, result in enumerate(results, 1):
        if found_share([result], right) > 0:
            return {"reason": "ranked_low", "rank": rank}
    files = {source.file_path for source in right}
    if any(result.file_path in files for result in results):
        return {"reason": "wrong_part"}
    return {"reason": "file_never_returned"}


def _evaluate(ctx: RunContext, searched: list[Searched]) -> CheckResult:
    status, found = Status.PASS, []
    shown = None
    for item in searched:
        ran = ctx.cli(
            "evaluate",
            "--student_search_results_path",
            str(item.run.path.relative_to(ctx.ws.root)),
            "--dataset_path",
            str(item.answers),
            timeout_s=120,
        )
        shown = shown or ran
        theirs = reported_recall(ran.output)
        if ran.returncode != 0 or not ran.clean:
            # Without a usable file, a clean error message is the right answer.
            if item.run.usable or not ran.clean:
                status, shown = Status.FAIL, ran
            found.append(f"{ended(ran)} on the {item.kind} questions")
        elif theirs is None:
            found.append(f"No recall@5 could be read for {item.kind}")
        elif abs(theirs - item.recall) > SAME:
            found.append(f"It says {theirs:.3f} for {item.kind}, we measured {item.recall:.3f}")
            if status == Status.PASS:
                status, shown = Status.WARN, ran
        else:
            found.append(f"{theirs:.3f} for {item.kind}, the same as ours")
    return ctx.result(
        "public.evaluate",
        "The evaluate command reports recall",
        status,
        ran=shown,
        subject_ref="VI.6",
        expected="It runs without an error and agrees with our recall@5",
        found=". ".join(found),
    )


def _moulinette(ctx: RunContext, searched: list[Searched]) -> CheckResult:
    id, title = "public.moulinette", "The moulinette accepts the results"
    if ctx.data.moulinette is None:
        return ctx.result(
            id,
            title,
            Status.SKIPPED,
            mandatory=False,
            found="It was not found, so recall is our own calculation.",
        )
    program = ctx.config.work_dir / "moulinette"
    shutil.copyfile(ctx.data.moulinette, program)
    program.chmod(0o755)
    statuses: list[Status] = []
    found: list[str] = []
    shown = None
    for item in searched:
        ran = ctx.run(
            str(program),
            "evaluate_student_search_results",
            str(item.run.path.relative_to(ctx.ws.root)),
            str(item.answers),
            "--k",
            str(K),
            "--max_context_length",
            "2000",
            timeout_s=120,
        )
        theirs = reported_recall(ran.output)
        if "valid: False" in ran.output or not item.run.path.is_file():
            status, text = Status.FAIL, f"The results for {item.kind} are not valid"
        elif theirs is None:
            status = Status.SKIPPED
            text = f"Its result for {item.kind} could not be read"
        elif theirs < BARS[item.kind]:
            status = Status.FAIL
            text = f"{theirs:.3f} for {item.kind}, but {BARS[item.kind]:.2f} is needed"
        elif abs(theirs - item.recall) > SAME:
            status = Status.WARN
            text = f"{theirs:.3f} for {item.kind}, but we measured {item.recall:.3f}"
        else:
            status, text = Status.PASS, f"{theirs:.3f} for {item.kind}"
        if status != Status.PASS and all(s == Status.PASS for s in statuses):
            shown = ran
        shown = shown or ran
        statuses.append(status)
        found.append(text)
    order = (Status.FAIL, Status.WARN, Status.SKIPPED, Status.PASS)
    worst = next(status for status in order if status in statuses)
    return ctx.result(
        id,
        title,
        worst,
        ran=shown,
        mandatory=worst != Status.SKIPPED,
        subject_ref="VI.7",
        expected="Valid results, 0.80 for docs and 0.50 for code",
        found=". ".join(found),
    )
