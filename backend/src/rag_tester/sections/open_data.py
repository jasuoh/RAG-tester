"""Scores the search on questions written by people, as a hint and never as a failure."""

from collections.abc import Iterator

from pydantic import JsonValue

from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import ended
from rag_tester.core.recall import Source
from rag_tester.core.search import search_questions
from rag_tester.planting.open_data import OpenItem
from rag_tester.planting.plant import plant

TITLES = {
    "squad": "Questions about Wikipedia articles (SQuAD 2.0)",
    "cosqa": "Web searches for Python functions (CoSQA)",
}
EXPECTED = {
    "squad": "A source that contains the answer, among the best 5",
    "cosqa": "A source with at least half of the function, among the best 5",
}


def _hit(item: OpenItem, sources: list[Source]) -> bool:
    needed = item.last - item.first
    if item.source == "cosqa":
        needed = (needed + 1) // 2
    return any(
        source.file_path == item.file_path
        and min(item.last, source.last_character_index)
        - max(item.first, source.first_character_index)
        >= needed
        for source in sources[:5]
    )


def open_data(ctx: RunContext) -> Iterator[CheckResult]:
    data = plant(ctx).open_data
    if not data.items:
        for name, title in TITLES.items():
            yield ctx.result(
                f"open_data.{name}",
                title,
                Status.SKIPPED,
                mandatory=False,
                found=data.problem or "Only part of full rehearsals.",
            )
        return
    run = search_questions(
        ctx, {item.id: item.question for item in data.items}, 5, scope="Open data"
    )
    crashed = run.ran.returncode != 0 or not run.ran.clean
    for name, title in TITLES.items():
        items = [item for item in data.items if item.source == name]
        missed = [item for item in items if not _hit(item, run.results.get(item.id, []))]
        found = len(items) - len(missed)
        misses: list[JsonValue] = [
            {
                "question": item.question,
                "expected": {
                    "file_path": item.file_path,
                    "first_character_index": item.first,
                    "last_character_index": item.last,
                },
                **_reason(item, run.results.get(item.id, [])),
            }
            for item in missed
        ]
        yield ctx.result(
            f"open_data.{name}",
            title,
            Status.WARN if crashed else Status.PASS,
            mandatory=False,
            ran=run.ran,
            expected=f"{EXPECTED[name]}. This is a hint only, the subject promises nothing here",
            found=ended(run.ran) if crashed else f"{found} of {len(items)}",
            details={"score": round(found / len(items), 3), "misses": misses},
        )


def _reason(item: OpenItem, sources: list[Source]) -> dict[str, JsonValue]:
    same = any(source.file_path == item.file_path for source in sources)
    return {"reason": "wrong_part" if same else "file_never_returned"}
