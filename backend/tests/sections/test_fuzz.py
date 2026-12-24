import random
from collections.abc import Callable, Iterator
from itertools import count, islice

import pytest

from conftest import MakeContext, by_id
from rag_tester.core.context import RunContext
from rag_tester.core.models import Status
from rag_tester.core.process import CommandResult
from rag_tester.sections import edge
from rag_tester.sections import fuzz as module
from rag_tester.sections.edge import prepare_small
from rag_tester.sections.fuzz import FuzzInput, finding_key, fuzz, fuzz_inputs, run_inputs


def inputs(seed: int, amount: int = 60) -> list[FuzzInput]:
    return list(islice(fuzz_inputs(random.Random(seed)), amount))


def clock(step: float) -> Callable[[], float]:
    ticks: Iterator[float] = (n * step for n in count())
    return lambda: next(ticks)


@pytest.fixture
def sliced(installed: MakeContext) -> MakeContext:
    def make(variant: str | None = None) -> RunContext:
        context = installed(variant)
        assert prepare_small(context) is None
        return context

    return make


def test_same_seed_same_inputs() -> None:
    assert inputs(1) == inputs(1)
    assert inputs(1) != inputs(2)


def test_inputs_do_not_depend_on_earlier_ones() -> None:
    before = inputs(5, 300)
    for seed in range(20):
        inputs(seed, 300)
    assert inputs(5, 300) == before


def test_kinds_take_turns() -> None:
    kinds = [item.kind for item in inputs(1)]
    assert kinds[0] == "argument" and kinds[1] == "dataset"
    assert kinds[2:12] == ["corpus"] * 10
    assert kinds[12:14] == ["argument", "dataset"]


def test_inputs_can_be_given_to_a_program() -> None:
    for item in inputs(3, 600):
        for part in item.argv:
            assert "\0" not in part
            assert len(part.encode()) < 131_000
        if "--save_directory" in item.argv:
            folder = item.argv[item.argv.index("--save_directory") + 1]
            assert folder.startswith("data/") and ".." not in folder
        assert "/" not in item.name and item.name not in (".", "..")
        assert len(item.name.encode()) <= 255


def test_correct_project_passes(sliced: MakeContext) -> None:
    results = by_id(fuzz(sliced(), clock=clock(6)))
    assert list(results) == ["fuzz.argument", "fuzz.dataset", "fuzz.corpus"]
    assert {r.id: r.found for r in results.values() if r.status != Status.PASS} == {}
    assert "input" in (results["fuzz.corpus"].found or "")


def test_budget_is_kept(sliced: MakeContext, monkeypatch: pytest.MonkeyPatch) -> None:
    context = sliced()
    started: list[int] = []

    def fake(*args: object, **options: object) -> CommandResult:
        started.append(1)
        return CommandResult(argv=["x"], returncode=0, output="", duration_s=1)

    monkeypatch.setattr(module, "prepare_small", lambda ctx: None)
    monkeypatch.setattr(context, "cli", fake)
    list(fuzz(context, clock=clock(20)))
    # The clock starts at 0 and is read once before each input: 20, 40, 60, 80, 100.
    assert len(started) == 5


def test_failure_keeps_the_exact_input(sliced: MakeContext) -> None:
    context = sliced("traceback_on_bad_json")
    result = by_id(fuzz(context, clock=clock(6)))["fuzz.dataset"]
    assert result.status == Status.FAIL
    findings = result.details["findings"]
    assert isinstance(findings, list) and isinstance(findings[0], dict)
    again = run_inputs(context, [FuzzInput.model_validate(findings[0]["input"])])
    assert again.traceback


def test_equal_tracebacks_are_one_finding(
    sliced: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = sliced()
    numbers = count()

    def fake(*args: object, **options: object) -> CommandResult:
        text = f'Traceback:\n  File "a.py", line 3\nValueError: {next(numbers)}'
        return CommandResult(argv=["x"], returncode=1, output=text, duration_s=1, traceback=True)

    monkeypatch.setattr(module, "prepare_small", lambda ctx: None)
    monkeypatch.setattr(context, "cli", fake)
    result = by_id(fuzz(context, clock=clock(5)))["fuzz.argument"]
    findings = result.details["findings"]
    assert isinstance(findings, list) and len(findings) == 1
    assert isinstance(findings[0], dict) and findings[0]["times"] == 8


@pytest.mark.parametrize(
    ("ran", "key"),
    [
        (
            {"traceback": True, "output": 'File "a.py", line 3, in f\n  x\nKeyError: 9'},
            "KeyError in a.py, line 3",
        ),
        ({"timed_out": True, "returncode": None, "output": ""}, "It was stopped"),
        ({"returncode": -11, "output": ""}, "It crashed"),
    ],
)
def test_finding_key(ran: dict[str, object], key: str) -> None:
    full = {"argv": ["x"], "returncode": 1, "duration_s": 1, **ran}
    assert finding_key(CommandResult.model_validate(full)).startswith(key)


def test_finding_names_the_students_own_code() -> None:
    output = (
        'File "/w/src/main.py", line 5, in main\n'
        'File "/w/.venv/lib/python3.13/site-packages/pydantic/main.py", line 847, in x\n'
        'File "/usr/local/lib/python3.13/json/decoder.py", line 1, in y\n'
        "pydantic_core._pydantic_core.ValidationError: 1 validation error"
    )
    ran = CommandResult(argv=["x"], returncode=1, output=output, duration_s=1, traceback=True)
    assert finding_key(ran) == "ValidationError in main.py, line 5"


def test_a_broken_file_is_found_among_ten(
    sliced: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = sliced()
    batch = [item for item in inputs(1) if item.kind == "corpus"][:10]

    def fake(*args: object, **options: object) -> CommandResult:
        bad = (context.ws.corpus / module.FOLDER / batch[6].name).exists()
        text = "Traceback (most recent call last):\nValueError" if bad else ""
        return CommandResult(argv=["x"], returncode=1, output=text, duration_s=1, traceback=bad)

    monkeypatch.setattr(context, "cli", fake)
    found = module.failures(context, batch)
    assert [item for item, _ in found] == [batch[6]]


def test_fuzzing_waits_as_long_as_the_edge_cases() -> None:
    limits = {name: module.input_limit([name, "x"]) for name in ("search", "answer_dataset")}
    assert limits == {"search": edge.SEARCH_LIMIT_S, "answer_dataset": edge.ANSWER_LIMIT_S}
