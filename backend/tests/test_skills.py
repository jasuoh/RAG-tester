"""Tests scripts/check_skills.py."""

import importlib.util
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts/check_skills.py"


def load() -> Callable[[Path], list[str]]:
    spec = importlib.util.spec_from_file_location("check_skills", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found: Callable[[Path], list[str]] = module.problems
    return found


GOOD = "---\nname: a\ndescription: Use when testing.\n---\n\nSee [more](more.md).\n"


def make(root: Path, text: str) -> Path:
    (root / "a").mkdir()
    (root / "a/SKILL.md").write_text(text)
    (root / "a/more.md").write_text("[back](SKILL.md) and [web](https://example.com)")
    return root


def test_good_skill(tmp_path: Path) -> None:
    assert load()(make(tmp_path, GOOD)) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (GOOD.replace("description: Use when testing.\n", ""), "description"),
        (GOOD.replace("name: a", "name: b"), "name"),
        (GOOD.replace("more.md", "gone.md"), "gone.md"),
        ("# No header\n", "name"),
    ],
)
def test_problems_are_named(tmp_path: Path, text: str, problem: str) -> None:
    assert any(problem in found for found in load()(make(tmp_path, text)))


def test_copied_skills_need_their_source(tmp_path: Path) -> None:
    make(tmp_path, GOOD)
    (tmp_path / "a/agents").mkdir()
    (tmp_path / "SOURCES.md").write_text("| a | https://github.com/x/y | 123 |\n")
    assert any("commit" in found for found in load()(tmp_path))
    (tmp_path / "SOURCES.md").write_text(f"| a | https://github.com/x/y | {'1f' * 20} |\n")
    assert any("LICENSE" in found for found in load()(tmp_path))


def test_no_skills_at_all(tmp_path: Path) -> None:
    assert load()(tmp_path) != []


def test_skills_of_this_repo() -> None:
    root = SCRIPT.parents[1]
    assert load()(root / ".agents/skills") == []
    assert (root / ".claude/skills/add-check/SKILL.md").is_file()
