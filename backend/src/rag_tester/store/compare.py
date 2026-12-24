"""Finds what changed between two runs."""

from collections.abc import Iterable, Sequence

from pydantic import BaseModel

from rag_tester.core.models import CheckResult, Section, Status

RANK = {Status.PASS: 0, Status.MANUAL: 0, Status.WARN: 1, Status.FAIL: 2}
MAIN = ("public.recall_docs", "public.recall_code", "planted.exact", "index.time", "public.time")
NUMBERS = (
    *MAIN,
    "planted.reworded",
    "open_data.squad",
    "open_data.cosqa",
    "answers.graded",
)


class Change(BaseModel):
    """One check in both runs."""

    id: str
    section: Section
    title: str
    before: Status
    after: Status
    found_before: str
    found_after: str


class Number(BaseModel):
    id: str
    title: str
    before: str
    after: str


class Changes(BaseModel):
    better: list[Change]
    worse: list[Change]
    unchanged: int
    only_one: int
    numbers: list[Number]


def main_numbers(results: Iterable[CheckResult]) -> list[CheckResult]:
    """Return the checks behind the five main numbers, with nothing but these numbers."""
    found = []
    for result in results:
        if result.id not in MAIN:
            continue
        details = {k: v for k, v in result.details.items() if k in ("recall", "bar", "seconds")}
        facts = result.details.get("facts")
        if isinstance(facts, list):
            details["facts"] = [{"state": f.get("state")} for f in facts if isinstance(f, dict)]
        found.append(result.model_copy(update={"command": None, "output": "", "details": details}))
    return found


def compare(before: Sequence[CheckResult], after: Sequence[CheckResult]) -> Changes:
    """Compare checks by id. A skipped check says nothing, so it counts as missing."""
    old = {result.id: result for result in before if result.status in RANK}
    new = {result.id: result for result in after if result.status in RANK}
    changes = Changes(
        better=[],
        worse=[],
        unchanged=0,
        only_one=len(old.keys() ^ new.keys()),
        numbers=[
            Number(
                id=id,
                title=new[id].title,
                before=old[id].found or "",
                after=new[id].found or "",
            )
            for id in NUMBERS
            if id in old and id in new
        ],
    )
    for id, was in old.items():
        now = new.get(id)
        if now is None:
            continue
        step = RANK[now.status] - RANK[was.status]
        if step == 0:
            changes.unchanged += 1
            continue
        change = Change(
            id=id,
            section=now.section,
            title=now.title,
            before=was.status,
            after=now.status,
            found_before=was.found or "",
            found_after=now.found or "",
        )
        (changes.better if step < 0 else changes.worse).append(change)
    return changes
