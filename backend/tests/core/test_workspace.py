import subprocess
from pathlib import Path

import pytest

from fixtures import make_data, make_student
from rag_tester.core.corpus import find_data
from rag_tester.core.workspace import ProjectError, Workspace, describe_project


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    make_data(tmp_path / "files")
    data = find_data([tmp_path / "files"])
    assert data.corpus is not None
    ws = Workspace.create(make_student(tmp_path / "student"), tmp_path / "work")
    ws.add_data("full", data.corpus, data)
    ws.add_data("slice", data.corpus, data, only=[Path("docs/serving/prefix_cache.md")])
    return ws


def test_path_with_spaces_and_accents(tmp_path: Path) -> None:
    ws = Workspace.create(make_student(tmp_path / "mon projet é"), tmp_path / "work dir")
    assert (ws.root / "src/__main__.py").is_file()


def test_only_the_last_commit_is_tested(tmp_path: Path) -> None:
    project = make_student(tmp_path / "student")
    (project / "Makefile").write_text("broken")
    (project / "new.py").write_text("")
    ws = Workspace.create(project, tmp_path / "work")
    assert (ws.root / "Makefile").read_text() != "broken"
    assert ws.uncommitted == ["Makefile", "new.py"]
    assert len(ws.commit) == 40


def test_project_folder_is_not_changed(tmp_path: Path) -> None:
    project = make_student(tmp_path / "student")
    before = {p: p.stat().st_mtime_ns for p in project.rglob("*")}
    Workspace.create(project, tmp_path / "work")
    assert {p: p.stat().st_mtime_ns for p in project.rglob("*")} == before


@pytest.mark.parametrize("state", ["missing", "no git", "no commit"])
def test_unusable_project_is_explained(tmp_path: Path, state: str) -> None:
    project = tmp_path / "student"
    if state != "missing":
        project.mkdir()
    if state == "no commit":
        subprocess.run(["git", "init", "-q", str(project)], check=True)
    with pytest.raises(ProjectError, match=r"commit|not found"):
        Workspace.create(project, tmp_path / "work")


def test_folder_inside_another_repository_is_refused(tmp_path: Path) -> None:
    outer = make_student(tmp_path / "outer")
    (outer / "inner").mkdir()
    with pytest.raises(ProjectError, match="commit"):
        Workspace.create(outer / "inner", tmp_path / "work")


def test_create_replaces_leftovers(tmp_path: Path) -> None:
    project = make_student(tmp_path / "student")
    Workspace.create(project, tmp_path / "work")
    assert Workspace.create(project, tmp_path / "work").root.is_dir()


def test_data_layout_follows_the_subject(workspace: Workspace) -> None:
    workspace.activate("full")
    data = workspace.root / "data"
    assert (data / "raw/vllm-0.10.1/README.md").is_file()
    assert (data / "datasets/UnansweredQuestions/dataset_docs_public.json").is_file()
    assert (data / "datasets/AnsweredQuestions/dataset_code_public.json").is_file()


def test_switching_data_keeps_each_index(workspace: Workspace) -> None:
    workspace.activate("full")
    (workspace.processed / "index").write_text("full")
    workspace.activate("slice")
    assert not (workspace.processed / "index").exists()
    assert len(list(workspace.corpus.rglob("*.md"))) == 1
    workspace.activate("full")
    assert (workspace.processed / "index").read_text() == "full"


def test_reset_index_keeps_the_corpus(workspace: Workspace) -> None:
    workspace.activate("slice")
    (workspace.processed / "index").write_text("x")
    workspace.reset_index()
    assert list(workspace.processed.iterdir()) == []
    assert workspace.corpus.is_dir()


def test_index_copy_restores_everything(workspace: Workspace) -> None:
    workspace.activate("slice")
    (workspace.processed / "index").write_text("good")
    page = workspace.corpus / "docs/serving/prefix_cache.md"
    with pytest.raises(RuntimeError), workspace.index_copy():
        (workspace.processed / "index").write_text("bad")
        page.unlink()
        raise RuntimeError
    assert (workspace.processed / "index").read_text() == "good"
    assert page.is_file()


def test_linked_data_is_not_an_uncommitted_file(tmp_path: Path) -> None:
    """The usual "data/" in .gitignore does not match a link called data."""
    project = make_student(tmp_path / "student")
    (tmp_path / "goinfre").mkdir()
    (project / "data").symlink_to(tmp_path / "goinfre")
    (project / "notes.txt").write_text("new")
    assert describe_project(project, tmp_path / "scratch").uncommitted == ["notes.txt"]


@pytest.mark.parametrize("target", ["../rag-data", "/goinfre/gone", "{tmp}/rag-data"])
def test_committed_data_link_is_replaced(tmp_path: Path, target: str) -> None:
    """`data/` in .gitignore does not match a link, so many commit one by accident."""
    student = make_student(tmp_path / "student")
    (tmp_path / "rag-data").mkdir()
    (tmp_path / "rag-data/mine.txt").write_text("mine")
    (student / "data").symlink_to(target.format(tmp=tmp_path))
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run([*git, "add", "-Af"], cwd=student, check=True)
    subprocess.run([*git, "commit", "-qm", "Link"], cwd=student, check=True)
    make_data(tmp_path / "files")
    workspace = Workspace.create(student, tmp_path / "work")
    files = find_data([tmp_path / "files"])
    assert files.corpus is not None
    workspace.add_data("full", files.corpus, files)
    workspace.activate("full")
    assert workspace.corpus.is_dir() and not workspace.data.is_symlink()
    assert (tmp_path / "rag-data/mine.txt").read_text() == "mine"
