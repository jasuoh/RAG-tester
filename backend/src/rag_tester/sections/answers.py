"""Lets the project answer questions and grades what it says."""

import random
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, JsonValue

from rag_tester.core import grading
from rag_tester.core.context import RunContext
from rag_tester.core.grading import contains, grade_answer
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import CommandResult, ended
from rag_tester.core.recall import Source
from rag_tester.core.schemas import (
    AnswerFile,
    AnswerResult,
    load_dataset,
    read_file,
    result_problems,
)
from rag_tester.core.search import SearchRun, search_questions
from rag_tester.core.seeds import rng_for
from rag_tester.planting.facts import is_hit
from rag_tester.planting.plant import plant

ASKED = 4
K = 5
DATASET_LIMIT_S = 600
SINGLE_LIMIT_S = 180
SCOPE = "Answers"


class Asked(BaseModel):
    """One question with what a good answer contains or means."""

    id: str
    kind: Literal["planted", "public", "open"]
    question: str
    expected: str | None = None
    reference: str


def answers(ctx: RunContext) -> Iterator[CheckResult]:
    asked = _choose(ctx)
    questions = {item.id: item.question for item in asked}
    search = search_questions(ctx, questions, K, scope=SCOPE)
    ran, found, problems = _answer(ctx, search, questions)
    yield ctx.result(
        "answers.format",
        "answer_dataset writes valid answers",
        Status.FAIL if problems else Status.PASS,
        ran=ran,
        subject_ref="VI.5",
        expected="A file that matches StudentSearchResultsAndAnswer, within 10 minutes",
        found=problems[0] if problems else f"{len(found)} answers in {ran.duration_s:.0f} seconds",
        details={"problems": [*problems[:20]]},
    )
    yield _single(ctx, asked)
    yield _planted(ctx, asked, found)
    yield _graded(ctx, asked, found)


# --- Choosing questions ------------------------------------------------------------


def _choose(ctx: RunContext) -> list[Asked]:
    rng = rng_for(ctx.config.seed, "answers")
    return [*_planted_questions(ctx, rng), *_public_questions(ctx, rng), *_open(ctx, rng)]


def _planted_questions(ctx: RunContext, rng: random.Random) -> Iterator[Asked]:
    """Choose facts the project finds, since a missed one says nothing about answers."""
    facts = plant(ctx).planting.facts
    run = search_questions(ctx, {fact.id: fact.question for fact in facts}, K, scope=SCOPE)
    known = [fact for fact in facts if is_hit(fact, run.results.get(fact.id, []))]
    for fact in rng.sample(known, min(ASKED, len(known))):
        yield Asked(
            id=fact.id,
            kind="planted",
            question=fact.question,
            expected=fact.value,
            reference=fact.sentence,
        )


def _public_questions(ctx: RunContext, rng: random.Random) -> Iterator[Asked]:
    files = [path for path in (ctx.data.docs_answered, ctx.data.code_answered) if path]
    for path in files:
        answered = [q for q in load_dataset(path).rag_questions if q.answer]
        for question in rng.sample(answered, min(ASKED // 2, len(answered))):
            yield Asked(
                id=question.question_id,
                kind="public",
                question=question.question,
                reference=question.answer,
            )


def _open(ctx: RunContext, rng: random.Random) -> Iterator[Asked]:
    items = [item for item in plant(ctx).open_data.items if item.source == "squad"]
    for item in rng.sample(items, min(ASKED, len(items))):
        yield Asked(
            id=item.id,
            kind="open",
            question=item.question,
            expected=item.answer,
            reference=item.answer,
        )


# --- Running ---------------------------------------------------------------------


def _answer(
    ctx: RunContext, search: SearchRun, questions: dict[str, str]
) -> tuple[CommandResult, dict[str, AnswerResult], list[str]]:
    if not search.usable:
        return search.ran, {}, [f"search_dataset must work first: {ended(search.ran)}"]
    root = ctx.ws.root
    folder = ctx.ws.data / "output/search_results_and_answer" / SCOPE
    ran = ctx.cli(
        "answer_dataset",
        "--student_search_results_path",
        str(search.path.relative_to(root)),
        "--save_directory",
        str(folder.relative_to(root)),
        timeout_s=DATASET_LIMIT_S,
    )
    if ran.returncode != 0 or not ran.clean:
        return ran, {}, [ended(ran)]
    content, problems = read_file(_written(folder, search.path.name), AnswerFile)
    if content is None:
        return ran, {}, problems
    problems += result_problems(content.search_results, questions, K, root)
    return ran, {item.question_id: item for item in content.search_results}, problems


def _written(folder: Path, name: str) -> Path:
    """Return the answer file. The subject shows no fixed name for it."""
    expected = folder / name
    others = sorted(folder.glob("*.json"), key=lambda path: path.stat().st_mtime)
    return expected if expected.exists() or not others else others[-1]


def _single(ctx: RunContext, asked: list[Asked]) -> CheckResult:
    question = asked[0].question if asked else "What is prefix caching?"
    ran = ctx.cli("answer", question, "--k", str(K), timeout_s=SINGLE_LIMIT_S)
    if ran.returncode != 0 or not ran.clean:
        problem = ended(ran)
    else:
        problem = "" if ran.output.strip() else "It printed nothing"
    return ctx.result(
        "answers.single",
        "answer works for a single question",
        Status.FAIL if problem else Status.PASS,
        ran=ran,
        subject_ref="VI.6",
        expected="An answer within 3 minutes",
        found=problem or f"An answer after {ran.duration_s:.0f} seconds",
    )


# --- Judging ---------------------------------------------------------------------


def planted_status(found: int, asked: int) -> Status:
    """Judge how many answers have the planted value. The small model may miss some."""
    if found == 0:
        return Status.FAIL if asked >= ASKED else Status.WARN
    return Status.WARN if found == 1 and asked > 1 else Status.PASS


def _planted(ctx: RunContext, asked: list[Asked], found: dict[str, AnswerResult]) -> CheckResult:
    title = "Answers contain the planted facts"
    items = [item for item in asked if item.kind == "planted"]
    if not items or not found:
        return ctx.result(
            "answers.planted",
            title,
            Status.SKIPPED,
            # Without answers the format check fails, without found facts planted.exact.
            mandatory=False,
            found="There are no answers to look at."
            if items
            else "No planted fact was retrieved, so none can be in an answer.",
        )
    right = [
        item
        for item in items
        if item.id in found and contains(found[item.id].answer, item.expected or "")
    ]
    return ctx.result(
        "answers.planted",
        title,
        planted_status(len(right), len(items)),
        subject_ref="VI.3",
        expected="At least 2 of 4, since the model is small",
        found=f"{len(right)} of {len(items)}",
    )


def _text(ctx: RunContext, source: Source) -> str:
    """Return the text of a source, or nothing if it is invalid."""
    path = ctx.ws.root / source.file_path
    if not source.file_path.startswith("data/raw/") or ".." in path.parts:
        return ""
    try:
        text = path.read_bytes().decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""
    return text[max(0, source.first_character_index) : max(0, source.last_character_index)]


def _graded(ctx: RunContext, asked: list[Asked], found: dict[str, AnswerResult]) -> CheckResult:
    title = "Read these answers yourself"
    items = [item for item in asked if item.id in found]
    if not items:
        return ctx.result(
            "answers.graded",
            title,
            Status.SKIPPED,
            mandatory=False,
            found="There are no answers to grade.",
        )
    embed = grading.load_embedder(ctx.config.cache_dir / "grader")
    shown: list[JsonValue] = []
    counts = dict.fromkeys(grading.Grade, 0)
    for item in items:
        result = found[item.id]
        sources = "\n".join(_text(ctx, source) for source in result.retrieved_sources)
        grade = grade_answer(
            result.answer,
            sources,
            item.expected,
            item.reference,
            embed,
            item.question,
            other_words=item.kind == "open",
        )
        counts[grade.grade] += 1
        shown.append(
            {
                "kind": item.kind,
                "question": item.question,
                "answer": result.answer[:5000],
                "reference": item.reference,
                "sources": [source.model_dump() for source in result.retrieved_sources],
                **grade.model_dump(mode="json"),
            }
        )
    return ctx.result(
        "answers.graded",
        title,
        Status.MANUAL,
        mandatory=False,
        subject_ref="VI.3",
        expected="Understandable, on point and based on the sources",
        found=", ".join(f"{count} {grade}" for grade, count in counts.items())
        + ". Our grades are only a hint",
        details={"answers": shown},
    )
