import pytest

from rag_tester.core.models import Status
from rag_tester.core.recall import Source, iou, recall_at_k, recall_status, time_status


def source(first: int, last: int, file: str = "a.md") -> Source:
    return Source(file_path=file, first_character_index=first, last_character_index=last)


def test_iou() -> None:
    assert iou(source(0, 100), source(0, 100)) == 1
    assert iou(source(0, 100), source(50, 150)) == pytest.approx(1 / 3)
    assert iou(source(0, 100), source(100, 200)) == 0
    assert iou(source(0, 100), source(0, 100, "b.md")) == 0
    assert iou(source(5, 5), source(5, 5)) == 0


@pytest.mark.parametrize(("shared", "recall"), [(100, 1.0), (99, 0.0)])
def test_iou_threshold(shared: int, recall: float) -> None:
    """100 of 2000 characters are exactly 0.05."""
    truth = {"q": [source(0, 2000)]}
    assert recall_at_k({"q": [source(0, shared)]}, truth, 5) == recall


def test_recall_is_mean_share_per_question() -> None:
    truth = {"one": [source(0, 9), source(50, 59)], "two": [source(0, 9)], "none": []}
    results = {"one": [source(0, 9)], "two": [source(70, 80), source(0, 9)]}
    assert recall_at_k(results, truth, 5) == pytest.approx(0.75)
    assert recall_at_k(results, truth, 1) == pytest.approx(0.25)


def test_missing_question_counts_as_zero() -> None:
    assert recall_at_k({}, {"q": [source(0, 9)]}, 5) == 0


def test_time_bands() -> None:
    bands = [time_status(s, 300, 600) for s in (300, 301, 600, 601)]
    assert bands == [Status.PASS, Status.WARN, Status.WARN, Status.FAIL]


@pytest.mark.parametrize(
    ("recall", "bar", "status"),
    [
        (0.79, 0.8, Status.FAIL),
        (0.80, 0.8, Status.WARN),
        (0.83, 0.8, Status.PASS),
        (0.49, 0.5, Status.FAIL),
        (0.50, 0.5, Status.WARN),
        (0.53, 0.5, Status.PASS),
    ],
)
def test_recall_bars(recall: float, bar: float, status: Status) -> None:
    assert recall_status(recall, bar) == status
