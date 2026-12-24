from pathlib import Path

from fixtures import make_data
from rag_tester.core.corpus import find_data, slice_files, small_files


def test_finds_data_at_any_depth(tmp_path: Path) -> None:
    make_data(tmp_path / "deep/er")
    (tmp_path / "deep/moulinette-ubuntu").write_text("")
    found = find_data([tmp_path])
    assert found.corpus == tmp_path / "deep/er/vllm-0.10.1"
    assert found.docs_answered == tmp_path / "deep/er/AnsweredQuestions/dataset_docs_public.json"
    assert found.code_unanswered == (
        tmp_path / "deep/er/UnansweredQuestions/dataset_code_public.json"
    )
    assert found.moulinette == tmp_path / "deep/moulinette-ubuntu"


def test_first_root_wins(tmp_path: Path) -> None:
    make_data(tmp_path / "a")
    make_data(tmp_path / "b")
    assert find_data([tmp_path / "b", tmp_path / "a"]).corpus == tmp_path / "b/vllm-0.10.1"


def test_second_root_fills_gaps(tmp_path: Path) -> None:
    make_data(tmp_path / "b")
    (tmp_path / "a").mkdir()
    assert find_data([tmp_path / "a", tmp_path / "b"]).corpus == tmp_path / "b/vllm-0.10.1"


def test_missing_data_is_none(tmp_path: Path) -> None:
    found = find_data([tmp_path, tmp_path / "missing"])
    assert found.corpus is None and found.docs_answered is None


def test_empty_corpus_folder_does_not_count(tmp_path: Path) -> None:
    (tmp_path / "vllm-0.10.1").mkdir()
    assert find_data([tmp_path]).corpus is None


def test_virtualenv_and_outputs_are_not_searched(tmp_path: Path) -> None:
    make_data(tmp_path / ".venv")
    make_data(tmp_path / "data/output")
    assert find_data([tmp_path]).corpus is None


def test_linked_folder_is_followed_once(tmp_path: Path) -> None:
    make_data(tmp_path / "goinfre")
    project = tmp_path / "project"
    project.mkdir()
    (project / "data").symlink_to(tmp_path / "goinfre")
    (project / "loop").symlink_to(project)
    assert find_data([project]).corpus == project / "data/vllm-0.10.1"


def test_slice_takes_useful_files_and_repeats(tmp_path: Path) -> None:
    make_data(tmp_path)
    corpus = tmp_path / "vllm-0.10.1"
    chosen = slice_files(corpus, seed=3, count=20)
    assert len(chosen) == 20 and chosen == slice_files(corpus, seed=3, count=20)
    assert chosen != slice_files(corpus, seed=4, count=20)
    assert {path.parts[0] for path in chosen} == {"docs", "vllm"}
    assert len(slice_files(corpus, seed=3, count=300)) == 52


def test_corpus_unpacked_into_a_folder_of_the_same_name(tmp_path: Path) -> None:
    make_data(tmp_path / "vllm-0.10.1")
    found = find_data([tmp_path])
    assert found.corpus == tmp_path / "vllm-0.10.1/vllm-0.10.1"
    assert found.docs_answered is not None


def test_small_files_are_few_and_short(tmp_path: Path) -> None:
    make_data(tmp_path)
    corpus = tmp_path / "vllm-0.10.1"
    (corpus / "docs/huge.md").write_text("x" * 50_000)
    for n in range(60):
        (corpus / f"docs/extra{n}.md").write_text("Some text. " * 50)
    files = small_files(corpus, 7)
    assert len(files) == 40 and Path("docs/huge.md") not in files
    assert files == small_files(corpus, 7)
    assert {path.suffix for path in files} == {".md", ".py"}
