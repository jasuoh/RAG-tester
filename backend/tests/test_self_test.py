"""Tests the tester itself: whole rehearsals on the correct and on every broken project.

Takes a few minutes, so it only runs with: uv run pytest -n 4 -m self_test
"""

from fnmatch import fnmatch
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure, related_checks, variant_names
from rag_tester.core.bonus import BonusConfig
from rag_tester.core.engine import run_rehearsal
from rag_tester.core.models import CheckResult, Event, Status, Verdict
from rag_tester.sections import fuzz

ALL = BonusConfig.model_validate(
    {
        "semantic": {"search_args": "--method semantic"},
        "hybrid": {"search_args": "--method hybrid"},
        "incremental": {"enabled": True},
        "caching": {"enabled": True},
        "http": {"command": "serve --port {port}"},
    }
)

pytestmark = pytest.mark.self_test


@pytest.fixture(autouse=True)
def short_fuzzing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fuzz, "BUDGET_S", 5)


def rehearse(
    make_context: MakeContext, variant: str | None = None, seed: int = 7
) -> tuple[Verdict, dict[str, CheckResult]]:
    config = make_context(variant).config.model_copy(update={"seed": seed, "bonus": ALL})
    events: list[Event] = []
    verdict = run_rehearsal(config, events.append)
    results = [CheckResult.model_validate(e.payload) for e in events if e.kind == "check"]
    return verdict, by_id(results)


def with_status(results: dict[str, CheckResult], *wanted: Status) -> dict[str, str]:
    return {r.id: r.found for r in results.values() if r.status in wanted}


@pytest.mark.parametrize("variant", variant_names())
def test_variant_is_caught_by_its_check_only(make_context: MakeContext, variant: str) -> None:
    verdict, results = rehearse(make_context, variant)
    check, status = expected_failure(variant)
    assert results[check].status == status, results[check].found
    failed = with_status(results, Status.FAIL)
    expected = [check, *related_checks(variant)]
    unrelated = {n: why for n, why in failed.items() if not any(fnmatch(n, e) for e in expected)}
    assert unrelated == {}
    mandatory = any(results[name].mandatory for name in failed)
    assert verdict == (Verdict.NOT_READY if mandatory else Verdict.READY)


@pytest.mark.parametrize("seed", [1, 2, 3, 42, 999, 31337, 123456, 271828, 314159, 999999])
def test_correct_project_is_ready_with_any_seed(make_context: MakeContext, seed: int) -> None:
    verdict, results = rehearse(make_context, seed=seed)
    assert with_status(results, Status.FAIL, Status.WARN) == {}
    assert verdict == Verdict.READY


def test_nothing_is_left_behind(make_context: MakeContext, tmp_path: Path) -> None:
    rehearse(make_context)
    student = tmp_path / "student"
    assert not (student / "data").exists()
    assert not (student / ".venv").exists()
