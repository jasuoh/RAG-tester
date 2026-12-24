import json
import sys
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure
from rag_tester.core.context import RunContext
from rag_tester.core.models import Status, Verdict
from rag_tester.core.process import CommandResult
from rag_tester.core.verdict import verdict
from rag_tester.sections.public import public, reported_recall


def test_correct_project(indexed: MakeContext) -> None:
    results = by_id(public(indexed()))
    moulinette = results.pop("public.moulinette")
    assert moulinette.status == Status.SKIPPED and not moulinette.mandatory
    assert {r.id: r.found for r in results.values() if r.status != Status.PASS} == {}
    assert list(results) == [
        "public.format",
        "public.time",
        "public.recall_docs",
        "public.recall_code",
        "public.evaluate",
    ]
    assert set(results["public.recall_docs"].details["recall"]) == {"1", "3", "5", "10"}  # type: ignore[arg-type]


@pytest.mark.parametrize("variant", ["long_sources", "wrong_prefix"])
def test_variant_is_caught(indexed: MakeContext, variant: str) -> None:
    check, status = expected_failure(variant)
    assert by_id(public(indexed(variant)))[check].status == status


def test_missing_datasets_skip(indexed: MakeContext) -> None:
    context = indexed()
    context.data.code_answered = None
    results = by_id(public(context))
    assert results["public.recall_code"].status == Status.SKIPPED
    assert verdict(list(results.values())) == Verdict.INCOMPLETE


def slow_down(context: RunContext, monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    real = context.cli

    def cli(command: str, *args: str, **options: float) -> CommandResult:
        ran = real(command, *args, **options)  # type: ignore[arg-type]
        return ran.model_copy(update={"duration_s": seconds})

    monkeypatch.setattr(context, "cli", cli)


@pytest.mark.parametrize(
    ("seconds", "status"), [(4.5, Status.PASS), (4.6, Status.WARN), (9.1, Status.FAIL)]
)
def test_search_time_is_scaled(
    indexed: MakeContext, monkeypatch: pytest.MonkeyPatch, seconds: float, status: Status
) -> None:
    """Two files with 10 questions each: 4.5 s per file are 90 s per 200 questions."""
    context = indexed()
    slow_down(context, monkeypatch, seconds)
    assert by_id(public(context))["public.time"].status == status


def moulinette(context: RunContext, tmp_path: Path, output: str, code: int = 0) -> None:
    script = tmp_path / "moulinette-ubuntu"
    script.write_text(f"#!{sys.executable}\nprint({output!r})\nraise SystemExit({code})\n")
    context.data.moulinette = script


@pytest.mark.parametrize(
    ("output", "status", "found"),
    [
        ("Recall@5: 0.700 (70.0%)", Status.FAIL, "0.700"),
        ("Recall@5: 0.900 (90.0%)", Status.WARN, "we measured"),
        ("Recall@5: 1.000 (100.0%)", Status.PASS, "1.000"),
        ("Student data is valid: False", Status.FAIL, "not valid"),
        ("something new", Status.SKIPPED, "could not be read"),
    ],
)
def test_moulinette_decides(
    indexed: MakeContext, tmp_path: Path, output: str, status: Status, found: str
) -> None:
    context = indexed()
    moulinette(context, tmp_path, output)
    result = by_id(public(context))["public.moulinette"]
    assert result.status == status
    assert found in result.found


def test_moulinette_that_cannot_start_is_not_the_students_fault(
    indexed: MakeContext, tmp_path: Path
) -> None:
    context = indexed()
    moulinette(context, tmp_path, "GLIBC_2.99 not found", code=1)
    result = by_id(public(context))["public.moulinette"]
    assert result.status == Status.SKIPPED and not result.mandatory


def test_misses_are_explained(indexed: MakeContext) -> None:
    """Move the expected sources so that three questions are missed in three ways."""
    context = indexed()
    path = context.ws.data / "datasets/AnsweredQuestions/dataset_docs_public.json"
    data = json.loads(path.read_text())
    questions = data["rag_questions"]
    never = context.ws.corpus / "docs/never.md"
    never.write_text("Nothing here.")
    questions[0]["sources"] = [
        {
            "file_path": "data/raw/vllm-0.10.1/docs/never.md",
            "first_character_index": 0,
            "last_character_index": 12,
        }
    ]
    questions[1]["sources"][0].update(first_character_index=90_000, last_character_index=90_100)
    path.write_text(json.dumps(data))
    result = by_id(public(context))["public.recall_docs"]
    misses = result.details["misses"]
    assert isinstance(misses, list)
    assert [m["reason"] for m in misses] == ["file_never_returned", "wrong_part"]  # type: ignore[index, call-overload]
    assert misses[0]["question"] == questions[0]["question"]  # type: ignore[index, call-overload]


@pytest.mark.parametrize(
    ("text", "recall"),
    [
        ("Recall@1: 0.450 Recall@5: 0.650 Recall@10: 0.7", 0.65),
        ("recall@5 = 65.0 %", 0.65),
        ("{'recall@5': 0.65}", 0.65),
        ("Recall@50: 0.9", None),
        ("done", None),
    ],
)
def test_reading_recall(text: str, recall: float | None) -> None:
    assert reported_recall(text) == recall
