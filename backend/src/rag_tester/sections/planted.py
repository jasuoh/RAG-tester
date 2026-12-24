"""Asks for facts that did not exist a minute ago."""

from collections.abc import Iterator, Mapping
from pathlib import Path

from pydantic import JsonValue

from rag_tester.core.context import Planted, RunContext
from rag_tester.core.indexing import ensure_indexed
from rag_tester.core.models import CheckResult, Event, Status
from rag_tester.core.process import ended
from rag_tester.core.recall import Source
from rag_tester.core.search import SearchRun, search_questions
from rag_tester.planting.facts import Fact, covers_in_bytes, is_hit
from rag_tester.planting.plant import planned_place, plant, plant_again_in_slice

K = 10
BARS = {"docs": 0.80, "code": 0.50}
REWORDED_BAR = 0.50
SCOPE = "Planted facts"


def _show(ctx: RunContext, states: list[str]) -> None:
    ctx.emit(Event(kind="progress", payload={"facts": [*states]}))


def _search(ctx: RunContext, planted: Planted) -> SearchRun:
    questions = {fact.id: fact.question for fact in planted.planting.facts}
    return search_questions(ctx, questions, K, scope=SCOPE)


def _any_new_file(planted: Planted, run: SearchRun) -> bool:
    files = planted.planting.files
    return any(source.file_path in files for found in run.results.values() for source in found)


def planted(ctx: RunContext) -> Iterator[CheckResult]:
    if planned_place(ctx) == "full":
        # New files must meet an index without them, also after an interruption.
        ensure_indexed(ctx)
    world = plant(ctx)
    facts = world.planting.facts
    _show(ctx, ["open"] * len(facts))
    yield _index(ctx, world)

    first = world.where
    run = _search(ctx, world)
    stale = False
    if first == "full" and not _any_new_file(world, run):
        again = plant_again_in_slice(ctx, world)
        second = _search(ctx, again)
        if _any_new_file(again, second):
            stale, world, run = True, again, second
    yield _stale(ctx, first, stale, world)

    hits = {fact.id: is_hit(fact, run.results.get(fact.id, [])) for fact in facts}
    _show(ctx, ["found" if hits[fact.id] else "missed" for fact in facts])
    yield _exact(ctx, facts, run, hits)
    yield _reworded(ctx, facts)
    yield _offsets(ctx, world, run)
    yield _single(ctx, facts, hits)


def _index(ctx: RunContext, world: Planted) -> CheckResult:
    ran = world.ran
    new = len(world.planting.files) + len(world.open_data.files)
    fine = ran.returncode == 0 and ran.clean
    return ctx.result(
        "planted.index",
        "Indexing works again with new files",
        Status.PASS if fine else Status.FAIL,
        ran=ran,
        subject_ref="VI.1",
        expected=f"No error when the corpus has {new} new files",
        found=f"{ran.duration_s:.0f} seconds" if fine else ended(ran),
        details={"where": world.where},
    )


def _stale(ctx: RunContext, first: str, stale: bool, world: Planted) -> CheckResult:
    title = "New files are noticed without deleting the index"
    if first == "slice":
        return ctx.result(
            "planted.stale",
            title,
            Status.SKIPPED,
            mandatory=False,
            found="Only checked in full rehearsals of projects that index within 5 minutes.",
        )
    return ctx.result(
        "planted.stale",
        title,
        Status.WARN if stale else Status.PASS,
        ran=world.ran if stale else None,
        subject_ref="VI.1",
        expected="index adds new files to an existing index",
        found="New files were ignored until data/processed was deleted. "
        "Delete it before your defense if the corpus changes"
        if stale
        else "They were indexed",
    )


def _share(facts: list[Fact], hits: Mapping[str, bool], kind: str) -> tuple[int, int]:
    # The file with many bytes has its own check.
    judged = [hits[fact.id] for fact in facts if fact.kind == kind and not fact.many_bytes]
    return sum(judged), len(judged)


def _exact(
    ctx: RunContext, facts: list[Fact], run: SearchRun, hits: Mapping[str, bool]
) -> CheckResult:
    shares = {kind: _share(facts, hits, kind) for kind in BARS}
    good = all(found / total >= BARS[kind] for kind, (found, total) in shares.items())
    problem = "" if run.ran.returncode == 0 and run.ran.clean else f"{ended(run.ran)}. "
    return ctx.result(
        "planted.exact",
        "It finds facts nobody could prepare for",
        Status.PASS if good and not problem else Status.FAIL,
        ran=run.ran,
        subject_ref="VI.2",
        expected="80% of the facts in docs and 50% of those in code, among the best 5",
        found=problem
        + ", ".join(f"{found} of {total} in {kind}" for kind, (found, total) in shares.items()),
        details={
            "facts": [_fact(ctx, fact, run.results.get(fact.id, [])) for fact in facts],
            "problems": [*run.problems[:20]],
        },
    )


def _fact(ctx: RunContext, fact: Fact, sources: list[Source]) -> JsonValue:
    """Describe one fact and where the results landed."""
    lengths: dict[str, JsonValue] = {}
    for name in (fact.file_path, *(source.file_path for source in sources[:5])):
        length = _length(ctx.ws.root, name)
        if length is not None:
            lengths[name] = length
    return {
        "name": fact.name,
        "kind": fact.kind,
        "question": fact.question,
        "sentence": fact.sentence,
        "file_path": fact.file_path,
        "first": fact.first,
        "last": fact.last,
        "many_bytes": fact.many_bytes,
        "state": "found" if is_hit(fact, sources) else "missed",
        **_reason(fact, sources),
        "returned": [source.model_dump() for source in sources[:5]],
        "lengths": lengths,
    }


def _length(root: Path, name: str) -> int | None:
    if not name.startswith("data/raw/") or ".." in name:
        return None
    try:
        return len((root / name).read_text("utf-8", "replace"))
    except (OSError, ValueError):
        return None


def _reason(fact: Fact, sources: list[Source]) -> dict[str, JsonValue]:
    if is_hit(fact, sources):
        return {}
    for rank, source in enumerate(sources, 1):
        if is_hit(fact, [source]):
            return {"reason": "ranked_low", "rank": rank}
    if any(source.file_path == fact.file_path for source in sources):
        return {"reason": "wrong_part"}
    return {"reason": "file_never_returned"}


def _reworded(ctx: RunContext, facts: list[Fact]) -> CheckResult:
    run = search_questions(ctx, {fact.id: fact.reworded for fact in facts}, K, scope=SCOPE)
    hits = [fact for fact in facts if is_hit(fact, run.results.get(fact.id, []))]
    share = len(hits) / len(facts)
    crashed = not run.ran.clean
    missed: list[JsonValue] = [
        {
            "question": fact.reworded,
            "expected": {
                "file_path": fact.file_path,
                "first_character_index": fact.first,
                "last_character_index": fact.last,
            },
            **_reason(fact, run.results.get(fact.id, [])),
        }
        for fact in facts
        if fact not in hits
    ]
    status = Status.PASS if share >= REWORDED_BAR else Status.WARN
    return ctx.result(
        "planted.reworded",
        "It finds them when the question uses other words",
        Status.FAIL if crashed else status,
        ran=run.ran,
        subject_ref="VI.1",
        expected="At least half. The subject sets no limit, so this only warns",
        found=ended(run.ran) if crashed else f"{len(hits)} of {len(facts)}",
        details={"misses": missed},
    )


def _offsets(ctx: RunContext, world: Planted, run: SearchRun) -> CheckResult:
    fact = next(fact for fact in world.planting.facts if fact.many_bytes)
    text = world.planting.files[fact.file_path]
    # Another part of the file, shifted, may cover the fact by chance: the best one decides.
    best = next(
        (
            source
            for source in run.results.get(fact.id, [])
            if is_hit(fact, [source]) or covers_in_bytes(fact, source, text)
        ),
        None,
    )
    if best is not None and is_hit(fact, [best]):
        status, found = Status.PASS, "The range is correct"
    elif best is not None:
        status = Status.FAIL
        found = "The range counts bytes instead of characters, so it is too far back"
    else:
        status, found = Status.WARN, "The file or the right part was not among the results"
    return ctx.result(
        "planted.offsets",
        "Ranges count characters, also after Japanese text",
        status,
        ran=run.ran,
        subject_ref="VI.2",
        expected=f"{fact.file_path} [{fact.first}:{fact.last}]",
        found=found,
    )


def _single(ctx: RunContext, facts: list[Fact], hits: Mapping[str, bool]) -> CheckResult:
    title = "search prints the same source for a single question"
    # A result at the edge may drop out with another k, so one miss proves nothing.
    chosen = [fact for fact in facts if hits[fact.id]][:3]
    if not chosen:
        return ctx.result(
            "planted.single_search",
            title,
            Status.SKIPPED,
            mandatory=False,
            found="Not checked, because no fact was found.",
        )
    for fact in chosen:
        ran = ctx.cli("search", fact.question, "--k", "5", timeout_s=120)
        if ran.returncode != 0 or not ran.clean:
            status, found = Status.FAIL, ended(ran)
            break
        if Path(fact.file_path).name in "".join(ran.output.split()):
            status, found = Status.PASS, "The file is in the output"
            break
        status, found = Status.FAIL, "The file is not in the output"
    return ctx.result(
        "planted.single_search",
        title,
        status,
        ran=ran,
        subject_ref="VI.2",
        expected=f"{fact.file_path}, as in search_dataset",
        found=found,
    )
