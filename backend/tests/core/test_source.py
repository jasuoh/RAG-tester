from pathlib import Path

import pytest

from rag_tester.core.source import ProjectSource

MODELS = """
import uuid
import pydantic
from pydantic import BaseModel as Base, Field

class MinimalSource(Base):
    file_path: str
    first_character_index: int
    last_character_index: int

class UnansweredQuestion(pydantic.BaseModel):
    question_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question: str
    extra: int = 0
"""


def source(tmp_path: Path, **files: str) -> ProjectSource:
    for name, text in files.items():
        file = tmp_path / "src" / (name.replace("__", "/") + ".py")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    return ProjectSource(tmp_path)


def test_complete_models_have_no_problem(tmp_path: Path) -> None:
    problems = source(tmp_path, a__b__models=MODELS).model_problems()
    assert "MinimalSource" not in problems and "UnansweredQuestion" not in problems
    assert problems["RagDataset"] == "not found"


def test_model_may_inherit_from_another_file(tmp_path: Path) -> None:
    child = "class AnsweredQuestion(UnansweredQuestion):\n    sources: list\n    answer: str\n"
    problems = source(tmp_path, one=child, two=MODELS).model_problems()
    assert "AnsweredQuestion" not in problems


@pytest.mark.parametrize(
    ("code", "problem"),
    [
        ("class MinimalSource:\n    file_path: str\n", "not a pydantic model"),
        (
            "from pydantic import BaseModel\nclass MinimalSource(BaseModel):\n    file_path: str\n",
            "missing first_character_index, last_character_index",
        ),
        ("class MinimalSource(MinimalSource):\n    pass\n", "not a pydantic model"),
    ],
)
def test_wrong_model_is_explained(tmp_path: Path, code: str, problem: str) -> None:
    assert source(tmp_path, models=code).model_problems()["MinimalSource"] == problem


def test_unreadable_source_does_not_stop_the_analysis(tmp_path: Path) -> None:
    analysed = source(tmp_path, bad="def (", good=MODELS)
    (tmp_path / "src/binary.py").write_bytes(b"\xff\x00")
    assert "MinimalSource" not in analysed.model_problems()


@pytest.mark.parametrize(
    ("code", "used"),
    [
        ("import moulinette", True),
        ("import subprocess\nsubprocess.run(['./moulinette', 'x'])", True),
        ("import os\nos.system(f'./moulinette {1}')", True),
        ('"""Scored by the moulinette."""\nprint("the moulinette decides")  # moulinette', False),
    ],
)
def test_moulinette_use(tmp_path: Path, code: str, used: bool) -> None:
    assert bool(source(tmp_path, main=code).moulinette_uses()) is used


def test_imports_and_missing_docstrings(tmp_path: Path) -> None:
    code = "from tqdm.auto import tqdm\ndef a():\n    '''Doc.'''\ndef b():\n    pass\n"
    analysed = source(tmp_path, main=code)
    assert analysed.imports("tqdm") and not analysed.imports("fire")
    assert analysed.missing_docstrings() == (["src/main.py: b"], 2)
