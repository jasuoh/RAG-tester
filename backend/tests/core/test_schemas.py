import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from rag_tester.core.schemas import check_search_file, load_dataset

QUESTIONS = {"q1": "What is it?", "q2": "Where is it?"}
FILE = "data/raw/vllm-0.10.1/docs/ä.md"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / FILE).parent.mkdir(parents=True)
    (tmp_path / FILE).write_text("ä" * 3000)
    (tmp_path / "data/secret.md").write_text("x" * 100)
    return tmp_path


def source(first: int = 0, last: int = 2000, file: str = FILE) -> dict[str, Any]:
    return {"file_path": file, "first_character_index": first, "last_character_index": last}


def content() -> dict[str, Any]:
    return {
        "k": 2,
        "search_results": [
            {
                "question_id": id,
                "question": text,
                "retrieved_sources": [source(), source(2999, 3000)],
            }
            for id, text in QUESTIONS.items()
        ],
    }


def check(root: Path, data: Any) -> list[str]:
    path = root / "out.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return check_search_file(path, QUESTIONS, 2, root)[1]


def test_correct_file(root: Path) -> None:
    results, problems = check_search_file(root / "none.json", QUESTIONS, 2, root)
    assert results == {} and "was not written" in problems[0]
    assert check(root, content()) == []


def test_extra_fields_are_allowed(root: Path) -> None:
    data = content()
    data["model"] = "x"
    data["search_results"][0]["retrieved_sources"][0]["score"] = 0.3
    assert check(root, data) == []


def first(data: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = data["search_results"][0]
    return result


def set_source(**fields: Any) -> Callable[[dict[str, Any]], None]:
    return lambda data: first(data)["retrieved_sources"][0].update(fields)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["search_results"].pop(), "1 question is missing"),
        (lambda d: first(d).update(question_id="q2"), "more than once"),
        (lambda d: first(d).update(question_id="q9"), "was never asked"),
        (lambda d: first(d).update(question="Other?"), "text of question q1 was changed"),
        (lambda d: d.update(k=5), "k is 5 instead of 2"),
        (lambda d: first(d)["retrieved_sources"].append(source()), "3 sources, but k is 2"),
        (set_source(file_path="data/raw/vllm-0.10.1/no.md"), "does not exist"),
        (set_source(file_path="vllm-0.10.1/docs/ä.md"), "does not start with data/raw/"),
        (set_source(file_path="data/raw/../secret.md"), "does not exist"),
        (set_source(first_character_index=2000, last_character_index=3001), "3000 characters"),
        (set_source(first_character_index=9, last_character_index=3), "ends before it starts"),
        (set_source(first_character_index=0, last_character_index=2001), "2001 characters long"),
        (set_source(first_character_index=0, last_character_index=0), "is empty"),
        (set_source(first_character_index=-1), "starts at -1"),
        (lambda d: first(d).pop("retrieved_sources"), "retrieved_sources"),
    ],
)
def test_format_problem_is_found(
    root: Path, change: Callable[[dict[str, Any]], Any], message: str
) -> None:
    data = content()
    change(data)
    problems = check(root, data)
    assert any(message in problem for problem in problems), problems


@pytest.mark.parametrize("text", ["", "[]", "{", '{"search_results": 3, "k": 1}'])
def test_unreadable_file(root: Path, text: str) -> None:
    assert len(check(root, text)) >= 1


def test_dataset_with_and_without_sources(tmp_path: Path) -> None:
    path = tmp_path / "d.json"
    path.write_text(
        json.dumps(
            {
                "rag_questions": [
                    {"question_id": "a", "question": "A?", "answer": "x", "sources": [source()]},
                    {"question_id": "b", "question": "B?"},
                ]
            }
        )
    )
    dataset = load_dataset(path)
    assert dataset.questions == {"a": "A?", "b": "B?"}
    assert list(dataset.truth) == ["a"]
