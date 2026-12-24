"""Builds fake student projects and mini data for tests."""

import importlib.util
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rag_tester.core.models import Status

FIXTURES = Path(__file__).parents[2] / "fixtures"
LOCAL_ONLY = shutil.ignore_patterns(".venv", "data", "__pycache__", ".mypy_cache")


def _variants() -> dict[str, dict[str, Any]]:
    return tomllib.loads((FIXTURES / "variants.toml").read_text())


def variant_names() -> list[str]:
    return list(_variants())


def expected_failure(variant: str) -> tuple[str, Status]:
    entry = _variants()[variant]
    return entry["check"], Status(entry["status"])


def related_checks(variant: str) -> list[str]:
    """Checks that may fail for the same reason as the expected one, with * for any."""
    return list(_variants()[variant].get("related", []))


def make_student(target: Path, variant: str | None = None) -> Path:
    """Create a committed git repository of the fake project."""
    shutil.copytree(FIXTURES / "student", target, ignore=LOCAL_ONLY)
    if variant is not None:
        for edit in _variants()[variant]["edits"]:
            file = target / edit["file"]
            text = file.read_text()
            if text.count(edit["old"]) != 1:
                raise ValueError(f"{variant}: text to replace is not unique in {edit['file']}")
            file.write_text(text.replace(edit["old"], edit["new"]))
    git = ["git", "-c", "user.name=student", "-c", "user.email=student@example.com"]
    # Newer versions of git would tidy up in the background while a test looks at the folder.
    git += ["-c", "maintenance.auto=false"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "Submit project"]):
        subprocess.run([*git, *args], cwd=target, check=True)
    return target


def make_data(target: Path) -> None:
    """Write the mini corpus and mini public datasets."""
    spec = importlib.util.spec_from_file_location("make_data", FIXTURES / "make_data.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    build: Callable[[Path], None] = module.make_data
    build(target)
