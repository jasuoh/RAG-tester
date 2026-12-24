"""The subject's measure: how many of the right sources were found."""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from rag_tester.core.models import Status

MIN_IOU = 0.05
CLOSE = 0.03


class Source(BaseModel):
    """A range of characters in a file, end excluded."""

    file_path: str
    first_character_index: int
    last_character_index: int


def iou(a: Source, b: Source) -> float:
    """Return the shared part of two ranges: 0 for none, 1 for the same range."""
    if a.file_path != b.file_path:
        return 0.0
    shared = min(a.last_character_index, b.last_character_index) - max(
        a.first_character_index, b.first_character_index
    )
    if shared <= 0:
        return 0.0
    lengths = (s.last_character_index - s.first_character_index for s in (a, b))
    return shared / (sum(lengths) - shared)


def found_share(results: Sequence[Source], truth: Sequence[Source]) -> float:
    """Return the share of the right sources that overlap a result."""
    hits = sum(any(iou(result, right) >= MIN_IOU for result in results) for right in truth)
    return hits / len(truth)


def recall_at_k(
    results: Mapping[str, Sequence[Source]], truth: Mapping[str, Sequence[Source]], k: int
) -> float:
    """Return the mean share over all questions that have right sources."""
    shares = [found_share(results.get(id, [])[:k], right) for id, right in truth.items() if right]
    return sum(shares) / len(shares) if shares else 0.0


def recall_status(recall: float, bar: float) -> Status:
    """Judge a recall; one just above the bar is a warning."""
    recall = round(recall, 6)
    if recall < bar:
        return Status.FAIL
    return Status.WARN if recall < round(bar + CLOSE, 6) else Status.PASS


def time_status(seconds: float, warn_after: float, fail_after: float) -> Status:
    if seconds > fail_after:
        return Status.FAIL
    return Status.WARN if seconds > warn_after else Status.PASS
