import os
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure
from rag_tester.core.context import RunContext
from rag_tester.core.models import Mode, Status
from rag_tester.core.process import CommandResult
from rag_tester.sections import edge as module
from rag_tester.sections.edge import EdgeCase, chunk_size, edge, edge_cases, run_cases

TARGETS = [
    "query",
    "k",
    "dataset",
    "answer_dataset",
    "evaluate",
    "index",
    "corpus",
    "output",
    "commands",
]


@pytest.fixture
def sliced(installed: MakeContext) -> MakeContext:
    """A project with a finished index of the slice."""

    def make(variant: str | None = None) -> RunContext:
        context = installed(variant)
        assert module.prepare_small(context) is None
        return context

    return make


def target(case: EdgeCase) -> str:
    return case.id.split(".")[1]


def test_every_row_of_the_spec_has_cases() -> None:
    cases = edge_cases()
    counts = {name: sum(target(case) == name for case in cases) for name in TARGETS}
    assert sum(counts.values()) == len(cases)
    assert counts == {
        "query": 16,
        "k": 7,
        "dataset": 10,
        "answer_dataset": 13,
        "evaluate": 13,
        "index": 6,
        "corpus": 5,
        "output": 2,
        "commands": 3,
    }
    assert len({case.id for case in cases}) == len(cases)
    quick = {case.id for case in cases if case.quick}
    assert quick == {
        "edge.query.empty",
        "edge.k.zero",
        "edge.k.negative",
        "edge.dataset.missing",
        "edge.dataset.malformed",
        "edge.index.never_built",
        "edge.commands.unknown",
    }


@pytest.mark.parametrize("name", TARGETS)
def test_correct_project_passes(sliced: MakeContext, name: str) -> None:
    cases = [case for case in edge_cases() if target(case) == name]
    results = by_id(run_cases(sliced(), cases))
    assert len(results) == len(cases)
    problems = {
        r.id: r.found for r in results.values() if r.status not in (Status.PASS, Status.SKIPPED)
    }
    assert problems == {}
    skipped = {r.id for r in results.values() if r.status == Status.SKIPPED}
    assert all("unreadable" in id or "locked" in id for id in skipped)


@pytest.mark.parametrize("variant", ["traceback_on_bad_json", "k_zero_returns_sources"])
def test_variant_is_caught(sliced: MakeContext, variant: str) -> None:
    check, status = expected_failure(variant)
    cases = [case for case in edge_cases() if case.id == check]
    result = by_id(run_cases(sliced(variant), cases))[check]
    assert result.status == status


def test_chunk_size_works(sliced: MakeContext) -> None:
    result = chunk_size(sliced())
    assert result.status == Status.PASS, result.found


def test_ignored_chunk_size_is_caught(sliced: MakeContext) -> None:
    check, status = expected_failure("ignored_chunk_size")
    result = chunk_size(sliced("ignored_chunk_size"))
    assert (result.id, result.status) == (check, status)


@pytest.mark.parametrize(
    ("longest", "status", "found"),
    [
        ({200: 200, 500: 500, 1000: 1000, 2000: 1990}, Status.PASS, ""),
        ({200: 201, 500: 500, 1000: 1000, 2000: 1990}, Status.FAIL, "201"),
        ({200: 150, 500: 400, 1000: 400, 2000: 480}, Status.FAIL, "no effect"),
        ({200: None, 500: 500, 1000: 1000, 2000: 1990}, Status.PASS, "refused"),
        ({200: None, 500: None, 1000: None, 2000: 1990}, Status.FAIL, "refused"),
        ({}, Status.FAIL, ""),
    ],
)
def test_judging_chunk_sizes(longest: dict[int, int | None], status: Status, found: str) -> None:
    got = module.judge_sizes(longest)
    assert got[0] == status and found in got[1]


def one(
    judge_output: CommandResult, context: RunContext, monkeypatch: pytest.MonkeyPatch
) -> Status:
    monkeypatch.setattr(context, "cli", lambda *args, **options: judge_output)
    case = EdgeCase("edge.query.x", "X", argv=lambda ctx: ["search", "x"])
    return next(iter(run_cases(context, [case]))).status


@pytest.mark.parametrize(
    ("ran", "status"),
    [
        ({"returncode": 1, "output": "Error: JSONDecodeError: line 1"}, Status.PASS),
        ({"returncode": 0, "output": "Traceback", "traceback": True}, Status.FAIL),
        ({"returncode": -11, "output": ""}, Status.FAIL),
        ({"returncode": None, "output": "", "timed_out": True}, Status.FAIL),
    ],
)
def test_only_crashes_fail(
    sliced: MakeContext, monkeypatch: pytest.MonkeyPatch, ran: dict[str, object], status: Status
) -> None:
    result = CommandResult.model_validate({"argv": ["x"], "duration_s": 1, **ran})
    assert one(result, sliced(), monkeypatch) == status


def test_cases_do_not_affect_each_other(sliced: MakeContext) -> None:
    context = sliced()
    cases = {case.id: case for case in edge_cases()}
    broken = [cases["edge.index.never_built"], cases["edge.corpus.missing"]]
    assert len(list(run_cases(context, broken))) == 2
    assert "data/raw/" in context.cli("search", "prefix cache").output


@pytest.mark.skipif(os.geteuid() != 0, reason="only root can read everything")
def test_permission_cases_skip_when_not_enforced(sliced: MakeContext) -> None:
    cases = [case for case in edge_cases() if case.id == "edge.dataset.unreadable"]
    result = next(iter(run_cases(sliced(), cases)))
    assert result.status == Status.SKIPPED and not result.mandatory


def test_each_index_file_is_damaged_in_turn(
    sliced: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = sliced()
    for n in range(12):
        (context.ws.processed / f"part{n}.bin").write_bytes(b"x" * (n + 1) * 1_000_000)
    seen: list[str] = []

    def cli(*args: str, **options: object) -> CommandResult:
        seen.extend(p.name for p in context.ws.processed.iterdir() if p.stat().st_size == 0)
        return CommandResult(argv=["x"], returncode=1, output="", duration_s=0)

    monkeypatch.setattr(context, "cli", cli)
    case = next(case for case in edge_cases() if case.id == "edge.index.emptied")
    assert next(iter(run_cases(context, [case]))).status == Status.PASS
    assert len(seen) == 10 and seen[0] == "part11.bin"


def test_fire_giving_up_on_huge_questions_only_warns(sliced: MakeContext) -> None:
    """Python Fire, which 42 requires, crashes on them by itself."""
    context = sliced()
    main = context.ws.root / "src/__main__.py"
    main.write_text(
        main.read_text().replace(
            "import sys\n",
            "import sys\nif any(len(a) > 9000 for a in sys.argv):\n    raise MemoryError\n",
            1,
        )
    )
    wanted = [case for case in edge_cases() if case.id in ("edge.query.long", "edge.query.huge")]
    results = by_id(run_cases(context, wanted))
    assert results["edge.query.long"].status == Status.PASS
    huge = results["edge.query.huge"]
    assert (huge.status, huge.mandatory) == (Status.WARN, False)


def test_long_input_is_shortened_for_display(sliced: MakeContext) -> None:
    case = next(case for case in edge_cases() if case.id == "edge.query.huge")
    result = next(iter(run_cases(sliced(), [case])))
    assert result.command is not None
    assert max(map(len, result.command)) < 200
    assert "100000 characters" in " ".join(result.command)


def test_quick_runs_only_quick_cases(indexed: MakeContext) -> None:
    context = indexed(mode=Mode.QUICK)
    results = by_id(edge(context))
    assert "edge.chunk_size" in results and len(results) == 8
    assert {r.status for r in results.values()} == {Status.PASS}


def test_project_folder_stays_clean(sliced: MakeContext) -> None:
    context = sliced()
    before = sorted(p for p in context.ws.data.rglob("*") if p.is_file())
    list(run_cases(context, [case for case in edge_cases() if target(case) == "dataset"]))
    after: list[Path] = sorted(p for p in context.ws.data.rglob("*") if p.is_file())
    assert after == before
