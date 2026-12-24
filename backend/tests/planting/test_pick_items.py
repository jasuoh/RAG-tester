import json
import random
from pathlib import Path

import pytest

from open_samples import cosqa_rows, squad_articles
from rag_tester.planting.open_data import OpenData, pick_items

FOLDERS = {"docs": ["docs/a"], "code": ["vllm/b", "vllm/c"]}


@pytest.fixture
def picked(tmp_path: Path) -> OpenData:
    (tmp_path / "s.json").write_text(json.dumps(squad_articles()))
    (tmp_path / "c.json").write_text(json.dumps(cosqa_rows()))
    return pick_items(
        tmp_path / "s.json",
        tmp_path / "c.json",
        FOLDERS,  # type: ignore[arg-type]
        random.Random(1),
    )


def test_ranges_match_text(picked: OpenData) -> None:
    assert {item.source for item in picked.items} == {"squad", "cosqa"}
    for item in picked.items:
        assert picked.files[item.file_path][item.first : item.last] == item.answer


def test_five_articles_and_all_good_functions(picked: OpenData) -> None:
    articles = [path for path in picked.files if path.endswith(".md")]
    assert len(articles) == 5
    code = "".join(text for path, text in picked.files.items() if path.endswith(".py"))
    assert "def good_0(" in code and "def good_11(" in code


def test_at_most_fifty_questions_each(tmp_path: Path, picked: OpenData) -> None:
    amounts = [sum(item.source == name for item in picked.items) for name in ("squad", "cosqa")]
    assert amounts == [50, 12]


def test_unparsable_long_and_repeated_functions_are_left_out(picked: OpenData) -> None:
    code = "".join(text for path, text in picked.files.items() if path.endswith(".py"))
    assert "print 'old'" not in code and "def long(" not in code
    assert code.count("def good_1(") == 1


def test_questions_without_answer_are_left_out(picked: OpenData) -> None:
    assert not any("impossible" in item.question for item in picked.items)


def test_paths_are_neutral(picked: OpenData) -> None:
    assert all("notes_" in path for path in picked.files)
    assert all(path.startswith("data/raw/vllm-0.10.1/") for path in picked.files)
