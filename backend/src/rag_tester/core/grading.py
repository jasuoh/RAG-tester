"""Grades generated answers without another language model. A hint, not a judgement."""

import re
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

Embedder = Callable[[Sequence[str]], Sequence[Sequence[float]]]

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CLOSE = 0.70
FAR = 0.40
GROUNDED = 0.70
INVENTED = 0.40
CUT_OFF_CHARS = 200


class Grade(StrEnum):
    GOOD = "good"
    WEAK = "weak"
    BAD = "bad"


class AnswerGrade(BaseModel):
    """`correct` is None if nobody can tell."""

    grade: Grade
    correct: bool | None
    similarity: float | None
    grounded: float
    readable: bool
    reason: str


def load_embedder(cache: Path) -> Embedder | None:
    """Load the small local model, or return None if it cannot be downloaded."""
    try:
        import fastembed  # Slow to import, and only this function needs it.

        model = fastembed.TextEmbedding(MODEL, cache_dir=str(cache))
    except Exception:
        return None
    return lambda texts: [list(map(float, vector)) for vector in model.embed(texts)]


def contains(answer: str, value: str) -> bool:
    """Tell whether an answer contains a value, ignoring how it is written."""
    text, wanted = _plain(answer), _plain(value)
    return re.search(rf"(?<![a-z\d]){re.escape(wanted)}(?!\d)", text) is not None


def _plain(text: str) -> str:
    joined = re.sub(r"(?<=\d)[,.' \u00a0\u202f](?=\d{3}(?!\d))", "", text.lower())
    return " ".join(re.findall(r"[^\W_]+", joined))


def _unreadable(answer: str) -> str | None:
    if not answer.strip():
        return "It is empty"
    if re.search(r"</?think>", answer):
        return "It contains leftover <think> text"
    words = answer.lower().split()
    for size, limit in ((1, 8), (3, 5), (8, 3)):
        groups = [tuple(words[n : n + size]) for n in range(0, len(words) - size + 1)]
        if size == 1:
            repeated = any(len(set(words[n : n + limit])) == 1 for n in range(len(words) - limit))
        else:
            repeated = bool(groups) and Counter(groups).most_common(1)[0][1] >= limit
        if repeated:
            return "It repeats itself"
    return None


NAME = re.compile(
    r"""
    [\w.-]*(?:/[\w.-]+)+          # paths
    | --[a-z][\w-]+               # options
    | \w*[a-z]\w*[A-Z]\w*         # CamelCase
    | \w+_\w+                     # snake_case
    | (?<=[a-z,] )[A-Z][\w-]+     # names inside a sentence
    | \d[\d.,]*\d | \d            # numbers
    """,
    re.X,
)


def _names(answer: str) -> list[str]:
    # Endless words from a stuck model would keep the search below busy for minutes.
    answer = re.sub(r"[\w./-]{200,}", " ", answer)
    without_lists = re.sub(r"^\s*\d+[.)]\s", "", answer, flags=re.M)
    found = (match.strip(".-/") for match in NAME.findall(without_lists))
    return list(dict.fromkeys(name for name in found if name))


FIGURE = re.compile(r"(?<![\w.\[])\d+(?:[.,]\d+)*(?![\w\]])")


def _other_numbers(answer: str, reference: str, question: str) -> bool:
    """Tell whether both name numbers, but not one in common. Meaning alone misses that."""
    asked = set(FIGURE.findall(question))
    said = set(FIGURE.findall(re.sub(r"^\s*\d+[.)]\s", "", answer, flags=re.M))) - asked
    wanted = set(FIGURE.findall(reference)) - asked
    return bool(said and wanted) and said.isdisjoint(wanted)


def _similarity(one: Sequence[float], other: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(one, other, strict=True))
    lengths = sum(a * a for a in one) ** 0.5 * sum(b * b for b in other) ** 0.5
    return round(dot / lengths, 3) if lengths else 0.0


def grade_answer(
    answer: str,
    sources_text: str,
    expected: str | None,
    reference: str | None,
    embed: Embedder | None,
    question: str = "",
    other_words: bool = False,
) -> AnswerGrade:
    """Grade one answer against an exact value, or else a reference answer.

    With `other_words`, a missing value proves nothing: "silica" is right for "oxides of silicon".
    """
    known = f"{sources_text}\n{question}"
    names = _names(answer)
    invented = [name for name in names if not contains(known, name)]
    grounded = round(1 - len(invented) / len(names), 2) if names else 1.0
    problem = _unreadable(answer)
    if problem:
        return AnswerGrade(
            grade=Grade.BAD,
            correct=None,
            similarity=None,
            grounded=grounded,
            readable=False,
            reason=problem,
        )

    correct: bool | None = None
    similarity = None
    if expected is not None:
        correct = contains(answer, expected)
        first = "It has the right value" if correct else "The right value is missing"
        if other_words and not correct:
            correct, first = None, "The expected words are missing, so compare it yourself"
    elif reference and embed:
        similarity = _similarity(*embed([answer, reference]))
        correct = True if similarity >= CLOSE else False if similarity < FAR else None
        first = {
            True: "It means the same as the reference",
            None: "It is only partly like the reference",
            False: "It says something else than the reference",
        }[correct]
        if _other_numbers(answer, reference, question):
            correct, first = False, "It has other numbers than the reference"
    else:
        first = "Nothing to compare it with"

    cut_off = len(answer) > CUT_OFF_CHARS and re.search(r"[\w,]\s*$", answer) is not None
    if correct is False and grounded < INVENTED:
        grade = Grade.BAD
    elif correct and grounded >= GROUNDED and not cut_off:
        grade = Grade.GOOD
    else:
        grade = Grade.WEAK
    return AnswerGrade(
        grade=grade,
        correct=correct,
        similarity=similarity,
        grounded=grounded,
        readable=True,
        reason=". ".join([first, *_remarks(cut_off, invented)]),
    )


def _remarks(cut_off: bool, invented: Sequence[str]) -> Iterable[str]:
    if cut_off:
        yield "It seems to be cut off"
    if invented:
        more = f" and {len(invented) - 3} more" if len(invented) > 3 else ""
        yield f"Not in the sources: {', '.join(invented[:3])}{more}"
