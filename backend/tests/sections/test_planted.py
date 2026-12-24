import subprocess
from pathlib import Path
from typing import Any

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure, make_student
from rag_tester.core.models import CheckResult, Mode, Status
from rag_tester.core.process import CommandResult
from rag_tester.sections.planted import planted


def facts(result: CheckResult) -> list[dict[str, Any]]:
    found = result.details["facts"]
    assert isinstance(found, list)
    return found  # type: ignore[return-value]


def test_correct_project(indexed: MakeContext) -> None:
    context = indexed()
    results = by_id(planted(context))
    assert {r.id: r.found for r in results.values() if r.status != Status.PASS} == {}
    assert list(results) == [
        "planted.index",
        "planted.stale",
        "planted.exact",
        "planted.reworded",
        "planted.offsets",
        "planted.single_search",
    ]
    shown = facts(results["planted.exact"])
    assert len(shown) == 20
    assert {fact["state"] for fact in shown} == {"found"}
    assert all(fact["returned"] and fact["file_path"] in fact["lengths"] for fact in shown)
    states = [e.payload["facts"] for e in context.events if "facts" in e.payload]  # type: ignore[attr-defined]
    assert states[0] == ["open"] * 20 and states[-1] == ["found"] * 20


def test_quick_uses_the_slice(indexed: MakeContext) -> None:
    context = indexed(mode=Mode.QUICK)
    results = by_id(planted(context))
    assert results["planted.exact"].status == Status.PASS
    assert results["planted.stale"].status == Status.SKIPPED
    assert not results["planted.stale"].mandatory
    context.ws.activate("full")
    assert not any("notes_" in path.name for path in context.ws.corpus.rglob("*"))


def test_slow_project_uses_the_slice(indexed: MakeContext) -> None:
    context = indexed()
    context.first_index_s = 301
    assert by_id(planted(context))["planted.stale"].status == Status.SKIPPED


@pytest.mark.parametrize("variant", ["hardcoded_answers", "byte_offsets", "stale_index"])
def test_variant_is_caught(indexed: MakeContext, variant: str) -> None:
    results = by_id(planted(indexed(variant)))
    check, status = expected_failure(variant)
    assert results[check].status == status, results[check].found
    also = {"hardcoded_answers": "planted.single_search", "byte_offsets": "planted.exact"}
    failed = {r.id for r in results.values() if r.status == Status.FAIL}
    assert failed <= {check, also.get(variant)}


def test_stale_index_is_the_only_problem(indexed: MakeContext) -> None:
    """Facts that appear after a clean index were indexed well, just not updated."""
    results = by_id(planted(indexed("stale_index")))
    assert results["planted.exact"].status == Status.PASS


def test_selective_indexer_passes(indexed: MakeContext, tmp_path: Path) -> None:
    """The subject lets a project index only what it finds useful."""
    student = make_student(tmp_path / "selective")
    engine = student / "src/engine.py"
    old = "p.suffix in BOUNDARIES and p.is_file()"
    text = engine.read_text()
    assert text.count(old) == 1
    engine.write_text(text.replace(old, old + '\n        and {"docs", "vllm"} & set(p.parts)'))
    author = ["-c", "user.name=s", "-c", "user.email=s@example.com"]
    subprocess.run(["git", *author, "commit", "-qam", "Select"], cwd=student, check=True)
    results = by_id(planted(indexed(project=student)))
    assert results["planted.exact"].status == Status.PASS


def test_failing_second_index_is_reported(indexed: MakeContext) -> None:
    context = indexed()
    (context.ws.root / "src/__main__.py").write_text("raise RuntimeError('broken')\n")
    results = by_id(planted(context))
    assert results["planted.index"].status == Status.FAIL
    assert results["planted.exact"].status == Status.FAIL


def test_single_search_accepts_wide_and_wrapped_tables(
    indexed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = indexed()
    real = context.cli

    def cli(command: str, *args: str, **options: Any) -> CommandResult:
        ran = real(command, *args, **options)
        if command == "search":
            lines = [ran.output[n : n + 9] for n in range(0, len(ran.output), 9)]
            return ran.model_copy(update={"output": "\n".join(lines)})
        return ran

    monkeypatch.setattr(context, "cli", cli)
    assert by_id(planted(context))["planted.single_search"].status == Status.PASS


def test_single_search_needs_only_one_of_three_facts(
    indexed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A result at the edge may drop out when a project searches with another k."""
    context = indexed()
    real = context.cli
    asked: list[str] = []

    def cli(command: str, *args: str, **options: Any) -> CommandResult:
        ran = real(command, *args, **options)
        if command == "search":
            asked.append(args[0])
            if len(asked) < 3:
                return ran.model_copy(update={"output": "something else"})
        return ran

    monkeypatch.setattr(context, "cli", cli)
    assert by_id(planted(context))["planted.single_search"].status == Status.PASS
    assert len(set(asked)) == 3
