import subprocess
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure, make_student
from rag_tester.core.models import Status
from rag_tester.sections.setup import lint_problems, make_rules, readme_first_line_ok, setup


def test_correct_project_passes_everything(make_context: MakeContext) -> None:
    context = make_context()
    results = by_id(list(setup(context)))
    problems = {r.id: r.found for r in results.values() if r.status != Status.PASS}
    assert problems == {}
    assert len(results) == 20
    context.ws.activate("full")
    assert (context.ws.corpus / "README.md").is_file()


@pytest.mark.parametrize(
    "variant",
    [
        "missing_make_rule",
        "missing_model",
        "no_fire",
        "readme_without_ai_note",
        "lint_without_mypy",
    ],
)
def test_variant_is_caught(make_context: MakeContext, variant: str) -> None:
    results = by_id(list(setup(make_context(variant))))
    check, status = expected_failure(variant)
    assert results[check].status == status
    assert [r.id for r in results.values() if r.status != Status.PASS] == [check]


def test_unusable_project_gives_one_clear_failure(
    make_context: MakeContext, tmp_path: Path
) -> None:
    folder = tmp_path / "plain"
    folder.mkdir()
    (result,) = setup(make_context(project=folder))
    assert (result.id, result.status) == ("setup.project", Status.FAIL)
    assert "commit" in result.found


def test_warnings_do_not_fail(make_context: MakeContext, tmp_path: Path) -> None:
    project = make_student(tmp_path / "other")
    (project / "note.txt").write_text("")
    engine = project / "src/engine.py"
    engine.write_text(engine.read_text().replace("BM25", "my own ranking"))
    commit = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qam", "x"]
    subprocess.run(commit, cwd=project, check=True)
    results = by_id(list(setup(make_context(project=project))))
    assert results["setup.uncommitted"].status == Status.WARN
    assert "note.txt" in results["setup.uncommitted"].found
    assert results["setup.lexical"].status == Status.WARN


def test_failed_install_stops_the_section(make_context: MakeContext, tmp_path: Path) -> None:
    project = make_student(tmp_path / "other")
    (project / "pyproject.toml").write_text("not toml [")
    commit = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qam", "x"]
    subprocess.run(commit, cwd=project, check=True)
    results = by_id(list(setup(make_context(project=project))))
    assert results["setup.install"].status == Status.FAIL
    assert results["setup.install"].command == ["uv", "sync"]
    assert "setup.lint" not in results


@pytest.mark.parametrize(
    ("line", "ok"),
    [
        ("*This project has been created as part of the 42 curriculum by a, b.*", True),
        ("_This project has been created as part of the 42 curriculum by a_", True),
        ("This project has been created as part of the 42 curriculum by a.", False),
        ("**This project has been created as part of the 42 curriculum by a.**", False),
        ("# RAG", False),
        ("", False),
    ],
)
def test_readme_first_line(line: str, ok: bool) -> None:
    assert readme_first_line_ok(line + "\n\ntext") is ok


def test_weak_readme_only_warns(make_context: MakeContext) -> None:
    context = make_context()
    readme = context.config.project / "README.md"
    text = readme.read_text().replace("AI was used to write this fixture.", "")
    readme.write_text(text.replace("above 0.80", "good"))
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run([*git, "commit", "-qam", "README"], cwd=context.config.project, check=True)
    results = by_id(list(setup(context)))
    assert {r.id: r.status for r in results.values() if r.status != Status.PASS} == {
        "setup.readme_ai": Status.WARN,
        "setup.readme_recall": Status.WARN,
    }


def test_make_rules() -> None:
    text = "CC := x\ninstall run: dep\n\techo a:b\n.PHONY: all\nlint:: x\nFLAGS=a:b\n"
    assert make_rules(text) == {"install", "run", ".PHONY", "lint"}


FLAGS = (
    "--warn-return-any --warn-unused-ignores --ignore-missing-imports "
    "--disallow-untyped-defs --check-untyped-defs"
)


@pytest.mark.parametrize(
    ("commands", "settings", "problems"),
    [
        (f"flake8 .\nmypy . {FLAGS}", "", []),
        ("uv run flake8 .\nuv run mypy . --strict --ignore-missing-imports", "", []),
        ("flake8 . && mypy .", FLAGS.replace("--", "").replace("-", "_"), []),
        (f"mypy . {FLAGS}", "", ["flake8"]),
        ("echo mypy\nflake8 .", "", ["mypy"]),
        (f"flake8 .\nmypy . {FLAGS}".replace("--warn-return-any", ""), "", ["--warn-return-any"]),
    ],
)
def test_lint_runs_what_the_subject_says(commands: str, settings: str, problems: list[str]) -> None:
    assert lint_problems(commands, settings) == problems
