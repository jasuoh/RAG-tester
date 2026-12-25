from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from conftest import MakeContext, by_id
from fixtures import expected_failure
from rag_tester.core.bonus import BonusConfig, BonusError, load_bonus
from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.search import SearchRun, search_questions
from rag_tester.core.server import Reply, StudentServer
from rag_tester.planting.facts import Fact
from rag_tester.sections import bonus as module
from rag_tester.sections.bonus import bonus, cache_status, incremental_status, try_bonus

ALL: dict[str, Any] = {
    "semantic": {"search_args": "--method semantic"},
    "hybrid": {"search_args": "--method hybrid"},
    "incremental": {"enabled": True},
    "caching": {"enabled": True},
    "http": {"command": "serve --port {port}"},
}


def run(context: RunContext, **settings: Any) -> dict[str, CheckResult]:
    context.config.bonus = BonusConfig.model_validate(settings)
    results = by_id(bonus(context))
    assert not any(result.mandatory for result in results.values())
    return results


@pytest.fixture
def project(installed: MakeContext) -> MakeContext:
    return installed


def test_correct_project_passes_all(project: MakeContext) -> None:
    results = run(project(), **ALL)
    assert list(results) == [f"bonus.{name}" for name in ALL]
    found = {r.id: (r.status, r.found) for r in results.values() if r.status != Status.PASS}
    # The fake project is too quick for its cache to save time.
    assert set(found) <= {"bonus.caching"}, found
    assert results["bonus.caching"].status in (Status.PASS, Status.MANUAL)


def test_empty_bonus_is_skipped(project: MakeContext) -> None:
    results = run(project())
    assert len(results) == 5
    assert {result.status for result in results.values()} == {Status.SKIPPED}


def test_lexical_search_is_not_semantic(project: MakeContext) -> None:
    results = run(project(), semantic={"search_args": "--method lexical"})
    assert results["bonus.semantic"].status == Status.FAIL


def test_hybrid_needs_the_exact_bar_too(
    project: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(module.BARS, "docs", 1.1)
    results = run(project(), hybrid={"search_args": "--method hybrid"})
    assert results["bonus.hybrid"].status == Status.FAIL


def test_unknown_arguments_fail_with_the_output(project: MakeContext) -> None:
    result = run(project(), semantic={"search_args": "--method nonsense"})["bonus.semantic"]
    assert result.status == Status.FAIL
    assert "method must be" in (result.output or "")


def test_stale_query_cache_is_caught(project: MakeContext) -> None:
    check, status = expected_failure("stale_query_cache")
    results = run(project("stale_query_cache"), caching={"enabled": True})
    assert results[check].status == status, results[check].found


def test_index_that_ignores_changes_is_not_incremental(project: MakeContext) -> None:
    results = run(project("stale_index"), incremental={"enabled": True})
    assert results["bonus.incremental"].status == Status.FAIL


def _never_find(monkeypatch: pytest.MonkeyPatch, chosen: Callable[[list[Fact]], Fact]) -> list[str]:
    """Let the search miss one fact each time, as a weak ranking does. Returns its question."""
    asked: list[str] = []
    real = search_questions

    def search(ctx: RunContext, questions: dict[str, str], *args: Any, **more: Any) -> SearchRun:
        if not asked:
            world = module._Bonus(ctx)
            facts = [*world.exact.facts, *world.other_facts().facts]
            asked.append(
                chosen([f for f in facts if f.kind == "docs" and not f.many_bytes]).question
            )
        run = real(ctx, questions, *args, **more)
        missed = [id for id, question in questions.items() if question == asked[0]]
        return run.model_copy(update={"results": run.results | {id: [] for id in missed}})

    monkeypatch.setattr(module, "search_questions", search)
    return asked


def test_a_fact_the_search_misses_is_not_the_fault_of_the_cache(
    project: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    _never_find(monkeypatch, lambda facts: facts[2])
    result = run(project(), caching={"enabled": True})["bonus.caching"]
    assert result.status in (Status.PASS, Status.MANUAL), result.found


def test_a_fact_the_search_misses_is_not_the_fault_of_indexing(
    project: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Half of these facts are the ones written after the first index.
    _never_find(monkeypatch, lambda facts: facts[len(facts) // 2 + 1])
    result = run(project(), incremental={"enabled": True})["bonus.incremental"]
    assert result.status == Status.PASS, result.found


def test_http_asks_for_a_fact_the_search_finds(
    project: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[Any] = []
    real = StudentServer.post

    def post(self: StudentServer, path: str, body: Any, timeout_s: float) -> Reply:
        sent.append(body)
        return real(self, path, body, timeout_s)

    monkeypatch.setattr(StudentServer, "post", post)
    first: list[str] = []
    real_search = search_questions

    def search(ctx: RunContext, questions: dict[str, str], *args: Any, **more: Any) -> SearchRun:
        run = real_search(ctx, questions, *args, **more)
        first[:] = [next(f for f in module._Bonus(ctx).exact.facts if not f.many_bytes).question]
        lost = [id for id, question in questions.items() if question in first]
        return run.model_copy(update={"results": run.results | {id: [] for id in lost}})

    monkeypatch.setattr(module, "search_questions", search)
    result = run(project(), http={"command": "serve --port {port}"})["bonus.http"]
    assert result.status == Status.PASS, result.found
    assert first and sent[0]["query"] != first[0]


@pytest.mark.parametrize(
    ("first", "second", "status"),
    [(20, 5, Status.PASS), (20, 21, Status.FAIL), (4, 5, Status.PASS)],
)
def test_incremental_speed(first: float, second: float, status: Status) -> None:
    assert incremental_status([], first, second)[0] == status


@pytest.mark.parametrize(
    ("first", "repeats", "status"),
    [
        (10.0, [5.0, 5.0, 5.0], Status.PASS),
        (10.0, [9.5, 9.5, 2.0], Status.MANUAL),
        (10.0, [11.0, 12.0, 13.0], Status.MANUAL),
    ],
)
def test_cache_gain(first: float, repeats: list[float], status: Status) -> None:
    assert cache_status(first, repeats)[0] == status


def test_http_stops_the_server(project: MakeContext) -> None:
    context = project()
    result = run(context, http={"command": "serve --port {port}"})["bonus.http"]
    assert result.status == Status.PASS, result.found
    root = str(context.ws.root)
    running = [
        entry for entry in Path("/proc").iterdir() if entry.name.isdigit() and _runs_in(entry, root)
    ]
    assert running == []


def _runs_in(process: Path, root: str) -> bool:
    try:
        return str((process / "cwd").resolve()).startswith(root)
    except OSError:
        return False


def test_http_never_ready_reports_output(
    project: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "READY_LIMIT_S", 2)
    result = run(project(), http={"command": "search hello"})["bonus.http"]
    assert result.status == Status.FAIL
    assert "retrieved_sources" in (result.output or "") or "index" in (result.output or "")


def test_http_wrong_field_fails(project: MakeContext) -> None:
    settings = {"command": "serve --port {port}", "query_field": "text"}
    result = run(project(), http=settings)["bonus.http"]
    assert result.status == Status.FAIL and "400" in (result.found or "")


def test_arguments_are_split_and_not_run_by_a_shell(project: MakeContext, tmp_path: Path) -> None:
    target = tmp_path / "created"
    run(project(), semantic={"search_args": f"--method semantic; touch {target}"})
    assert not target.exists()


def test_unbalanced_quotes(project: MakeContext) -> None:
    result = run(project(), semantic={"search_args": "--method 'semantic"})["bonus.semantic"]
    assert result.status == Status.FAIL and "quot" in (result.found or "").lower()


def test_try_shows_the_output(project: MakeContext) -> None:
    context = project()
    config = BonusConfig.model_validate(ALL)
    tried = try_bonus(context, config, "semantic")
    assert tried.ok and "retrieved_sources" in tried.output and "semantic" in tried.command
    tried = try_bonus(context, config, "http")
    assert tried.ok and "retrieved_sources" in tried.output
    config.hybrid.search_args = "--method wrong"
    assert not try_bonus(context, config, "hybrid").ok


def test_load_bonus(tmp_path: Path) -> None:
    assert load_bonus(tmp_path) is None
    file = tmp_path / "ragvex.toml"
    file.write_text('[bonus.http]\ncommand = "serve"\n[bonus.caching]\nenabled = true\n')
    loaded = load_bonus(tmp_path)
    assert loaded is not None and loaded.http.command == "serve" and loaded.caching.enabled


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("[bonus", "cannot be read"),
        ("[bonus.semantic]\nsearch = 'x'", "bonus.semantic.search"),
        ("[bonus.caching]\nenabled = 'maybe'", "bonus.caching.enabled"),
    ],
)
def test_bad_toml(tmp_path: Path, text: str, problem: str) -> None:
    (tmp_path / "ragvex.toml").write_text(text)
    with pytest.raises(BonusError, match=problem):
        load_bonus(tmp_path)
