import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from fixtures import expected_failure, make_data, make_student, variant_names


def run(cwd: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    return subprocess.run(
        argv, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )


def cli(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run(cwd, "uv", "run", "python", "-m", "src", *args)


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("fake")
    student = make_student(base / "student")
    make_data(base / "files")
    (student / "data/raw").mkdir(parents=True)
    (base / "files/vllm-0.10.1").rename(student / "data/raw/vllm-0.10.1")
    (student / "data/datasets").mkdir()
    for name in ("UnansweredQuestions", "AnsweredQuestions"):
        (base / "files" / name).rename(student / "data/datasets" / name)
    indexed = cli(student, "index", "--max_chunk_size", "2000")
    assert indexed.returncode == 0, indexed.stdout
    return student


@pytest.mark.parametrize("kind", ["docs", "code"])
def test_fake_project_reaches_the_subject_recall(project: Path, kind: str) -> None:
    name = f"dataset_{kind}_public.json"
    searched = cli(
        project,
        "search_dataset",
        f"--dataset_path=data/datasets/UnansweredQuestions/{name}",
        "--k=10",
        "--save_directory=data/output/search_results/UnansweredQuestions",
    )
    evaluated = cli(
        project,
        "evaluate",
        f"--student_search_results_path=data/output/search_results/UnansweredQuestions/{name}",
        f"--dataset_path=data/datasets/AnsweredQuestions/{name}",
    )
    assert "Traceback" not in searched.stdout + evaluated.stdout
    recall = re.search(r"Recall@5: ([\d.]+)", evaluated.stdout)
    assert recall is not None, evaluated.stdout
    assert float(recall[1]) >= 0.8


def test_fake_project_answers_from_its_sources(project: Path) -> None:
    dataset = project / "data/datasets/AnsweredQuestions/dataset_docs_public.json"
    item = json.loads(dataset.read_text())["rag_questions"][0]
    answered = cli(project, "answer", item["question"], "--k=5")
    assert item["answer"] in answered.stdout


@pytest.mark.parametrize(
    "args",
    [
        ["search", "", "--k=5"],
        ["search", "x", "--k=0"],
        ["search", "x", "--k=abc"],
        ["search", "[1, 2]", "--k=5"],
        ["index", "--max_chunk_size=0"],
        ["search_dataset", "--dataset_path=nope.json", "--save_directory=out"],
        ["evaluate", "--student_search_results_path=README.md", "--dataset_path=README.md"],
    ],
)
def test_fake_project_handles_odd_input(project: Path, args: list[str]) -> None:
    assert "Traceback" not in cli(project, *args).stdout


def test_fake_project_lints(project: Path) -> None:
    linted = run(project, "make", "lint")
    assert linted.returncode == 0, linted.stdout


def test_answered_questions_point_at_their_answer(tmp_path: Path) -> None:
    make_data(tmp_path)
    for kind in ("docs", "code"):
        text = (tmp_path / f"AnsweredQuestions/dataset_{kind}_public.json").read_text()
        questions = json.loads(text)["rag_questions"]
        assert len(questions) == 10
        for question in questions:
            for source in question["sources"]:
                file = tmp_path / source["file_path"].removeprefix("data/raw/")
                first, last = source["first_character_index"], source["last_character_index"]
                assert question["answer"] in file.read_text()[first:last]


def test_mini_corpus_is_the_same_every_time(tmp_path: Path) -> None:
    make_data(tmp_path / "a")
    make_data(tmp_path / "b")
    a, b = (
        {
            str(p.relative_to(tmp_path / n)): p.read_text()
            for p in (tmp_path / n).rglob("*.*")
            if p.is_file()
        }
        for n in ("a", "b")
    )
    assert a == b
    assert len([name for name in a if name.startswith("vllm-0.10.1/")]) == 60


@pytest.mark.parametrize("variant", variant_names())
def test_variant_changes_the_project(tmp_path: Path, variant: str) -> None:
    correct, broken = make_student(tmp_path / "a"), make_student(tmp_path / "b", variant)
    changed = run(tmp_path, "diff", "-rq", "--exclude=.git", str(correct), str(broken))
    assert changed.returncode == 1
    assert run(broken, "python3", "-m", "compileall", "-q", "src").returncode == 0
    check, _ = expected_failure(variant)
    assert "." in check
