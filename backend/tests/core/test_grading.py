import time
from pathlib import Path

import pytest

from rag_tester.core.grading import Embedder, Grade, contains, grade_answer, load_embedder

SOURCES = (
    "The Zorvex cache evicts entries after 4817 seconds. See vllm/core/cache.py and KVCacheManager."
)


def embedder(similarity: float) -> Embedder:
    other = (1 - similarity**2) ** 0.5
    return lambda texts: [[1.0, 0.0], [similarity, other]]


@pytest.mark.parametrize(
    ("answer", "value", "found"),
    [
        ("It takes 4,817 seconds.", "4817", True),
        ("It takes 4 817 seconds.", "4817", True),
        ("It takes 4817s.", "4817", True),
        ("It takes 48170 seconds.", "4817", False),
        ("Built by  the\nNormans!", "the Normans", True),
        ("Nothing here", "the Normans", False),
    ],
)
def test_value_with_other_formatting(answer: str, value: str, found: bool) -> None:
    assert contains(answer, value) == found


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ("  ", "empty"),
        ("<think>Let me see</think> It is 4817.", "think"),
        ("It is good. " * 8, "repeats"),
        ("the the the the the the the the the the the the", "repeats"),
    ],
)
def test_unreadable_is_bad(answer: str, reason: str) -> None:
    grade = grade_answer(answer, SOURCES, "4817", None, None)
    assert (grade.grade, grade.readable) == (Grade.BAD, False)
    assert reason in grade.reason.lower()


def test_right_and_grounded_is_good() -> None:
    grade = grade_answer(
        "The Zorvex cache does it after 4817 seconds.", SOURCES, "4817", None, None
    )
    assert (grade.grade, grade.correct, grade.grounded) == (Grade.GOOD, True, 1.0)


def test_cut_off_is_at_most_weak() -> None:
    answer = (
        "The Zorvex cache does it after 4817 seconds. "
        + "Entries "
        + "leave slowly, one by one, " * 3
    )
    answer += (
        "while other parts of the program keep working on requests from users who are still wait"
    )
    grade = grade_answer(answer, SOURCES, "4817", None, None)
    assert grade.grade == Grade.WEAK and "cut off" in grade.reason


def test_invented_names_lower_grounding() -> None:
    answer = "Use FooBarManager in src/foo/bar.py with 99 workers and KVCacheManager."
    grade = grade_answer(answer, SOURCES, "4817", None, None)
    assert grade.grounded == 0.25
    assert (grade.grade, grade.correct) == (Grade.BAD, False)
    assert "FooBarManager" in grade.reason


def test_words_of_the_question_are_not_invented() -> None:
    grade = grade_answer(
        "For OpenAI it is 4817.", SOURCES, "4817", None, None, question="And OpenAI?"
    )
    assert grade.grounded == 1


def test_numbered_lists_are_not_facts() -> None:
    answer = "1. The Zorvex cache\n2. It takes 4817 seconds"
    assert grade_answer(answer, SOURCES, "4817", None, None).grounded == 1


@pytest.mark.parametrize(
    ("similarity", "correct", "grade"),
    [(0.8, True, Grade.GOOD), (0.5, None, Grade.WEAK), (0.1, False, Grade.WEAK)],
)
def test_similarity(similarity: float, correct: bool | None, grade: Grade) -> None:
    result = grade_answer("It evicts entries.", SOURCES, None, "Ref", embedder(similarity))
    assert (result.correct, result.grade) == (correct, grade)
    assert result.similarity == similarity


def test_no_embedding_model_leaves_correct_unknown() -> None:
    result = grade_answer("It evicts entries.", SOURCES, None, "Ref", None)
    assert (result.correct, result.grade) == (None, Grade.WEAK)


@pytest.mark.usefixtures("offline")
def test_missing_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **options: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr("fastembed.TextEmbedding", broken)
    assert load_embedder(tmp_path) is None


@pytest.mark.parametrize(
    ("answer", "correct"),
    [
        ("The minimum version is 0.10.1.", False),
        ("The minimum version is 0.9.2.", True),
        ("At least 0.9.2, and 0.10.1 works too.", True),
        ("A recent version is needed.", True),
    ],
)
def test_another_number_than_the_reference_is_wrong(answer: str, correct: bool) -> None:
    reference = "The minimum version is 0.9.2."
    grade = grade_answer(answer, SOURCES, None, reference, lambda texts: [[1.0], [1.0]])
    assert grade.correct is correct
    assert ("other numbers" in grade.reason) is not correct


def test_open_questions_may_be_answered_in_other_words() -> None:
    answer = "Granite is mostly silica (SiO2)."
    grade = grade_answer(answer, SOURCES, "oxides of silicon", None, None, other_words=True)
    assert (grade.grade, grade.correct) == (Grade.WEAK, None)
    assert "expected words" in grade.reason
    strict = grade_answer(answer, SOURCES, "oxides of silicon", None, None)
    assert strict.correct is False


def test_a_stuck_model_is_graded_quickly() -> None:
    started = time.monotonic()
    for answer in ("a" * 20_000, "a/" * 10_000, "aB" * 10_000, "a." * 10_000, "a_" * 10_000):
        grade_answer(answer, SOURCES, "4817", None, None)
    assert time.monotonic() - started < 3
