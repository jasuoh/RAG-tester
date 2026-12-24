from typing import Any

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure
from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.sections import answers as module
from rag_tester.sections.answers import answers, planted_status


def cards(result: CheckResult) -> list[dict[str, Any]]:
    found = result.details["answers"]
    assert isinstance(found, list)
    return found  # type: ignore[return-value]


def test_correct_project(indexed: MakeContext) -> None:
    results = by_id(answers(indexed()))
    assert list(results) == [
        "answers.format",
        "answers.single",
        "answers.planted",
        "answers.graded",
    ]
    graded = results.pop("answers.graded")
    assert {r.id: r.found for r in results.values() if r.status != Status.PASS} == {}
    assert (graded.status, graded.mandatory) == (Status.MANUAL, False)
    shown = cards(graded)
    assert {card["kind"] for card in shown} == {"planted", "public"}
    planted = [card for card in shown if card["kind"] == "planted"]
    assert len(planted) == 4
    # The fake project sometimes quotes a similar fact about something else.
    assert sum(card["grade"] == "good" for card in planted) >= 2
    assert all(card["sources"] and card["question"] and card["reference"] for card in shown)


def test_empty_answers_are_caught(indexed: MakeContext) -> None:
    check, status = expected_failure("empty_answers")
    results = by_id(answers(indexed("empty_answers")))
    assert results[check].status == status
    assert results["answers.format"].status == Status.PASS


@pytest.mark.parametrize(
    ("found", "asked", "status"),
    [
        (0, 4, Status.FAIL),
        (1, 4, Status.WARN),
        (2, 4, Status.PASS),
        (0, 2, Status.WARN),
        (1, 1, Status.PASS),
    ],
)
def test_planted_counts(found: int, asked: int, status: Status) -> None:
    assert planted_status(found, asked) == status


def test_nothing_retrieved_skips(indexed: MakeContext, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "is_hit", lambda *args: False)
    results = by_id(answers(indexed()))
    assert results["answers.planted"].status == Status.SKIPPED
    assert not results["answers.planted"].mandatory
    assert results["answers.format"].status == Status.PASS


def test_only_retrieved_facts_are_asked(
    indexed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    allowed: list[str] = []

    def hit(fact: Any, *rest: object) -> bool:
        if len(allowed) < 2 and fact.name not in allowed:
            allowed.append(fact.name)
        return fact.name in allowed

    monkeypatch.setattr(module, "is_hit", hit)
    shown = cards(by_id(answers(indexed()))["answers.graded"])
    asked = [card["question"] for card in shown if card["kind"] == "planted"]
    assert len(asked) == 2
    assert all(any(name in question for name in allowed) for question in asked)


def test_a_crash_is_a_failure(indexed: MakeContext) -> None:
    context: RunContext = indexed()
    main = context.ws.root / "src/__main__.py"
    text = main.read_text()
    old = (
        "        search = load(student_search_results_path, StudentSearchResults)\n        answers"
    )
    assert old in text
    main.write_text(text.replace(old, "        raise SystemExit(3)\n" + old))
    results = by_id(answers(context))
    assert results["answers.format"].status == Status.FAIL
    assert results["answers.planted"].status == Status.SKIPPED
