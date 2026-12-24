from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fixtures import make_data, make_student
from rag_tester.api.main import Settings, create_app
from rag_tester.core import corpus_download, grading
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.downloads import Download
from rag_tester.core.models import CheckResult, Event, Mode
from rag_tester.planting import open_data
from rag_tester.store.repo import Repo

CACHE = Path.home() / ".cache/rag-tester-tests"

MakeContext = Callable[..., RunContext]


def by_id(results: Iterable[CheckResult]) -> dict[str, CheckResult]:
    """Collect a section's results and insist that their ids are unique."""
    found: dict[str, CheckResult] = {}
    for result in results:
        assert result.id not in found, "check ids must be unique"
        found[result.id] = result
    return found


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests off the network."""
    nowhere = Download(url="file:///nowhere.tar.gz", sha256="0" * 64)
    monkeypatch.setattr(corpus_download, "CORPUS", nowhere)
    for name in ("SQUAD", "COSQA"):
        nowhere = Download(url="file:///nowhere.json", sha256="0" * 64)
        monkeypatch.setattr(open_data, name, nowhere)
    monkeypatch.setattr(grading, "load_embedder", lambda cache: None)


@pytest.fixture
def make_context(tmp_path: Path) -> MakeContext:
    """Return a function that prepares a rehearsal of the fake project."""

    def make(
        variant: str | None = None, *, project: Path | None = None, mode: Mode = Mode.FULL
    ) -> RunContext:
        make_data(tmp_path / "files")
        config = RunConfig(
            project=project or make_student(tmp_path / "student", variant),
            data_roots=[tmp_path / "files"],
            work_dir=tmp_path / "work",
            cache_dir=CACHE,
            seed=7,
            mode=mode,
        )
        events: list[Event] = []
        context = RunContext(config, emit=events.append)
        context.events = events  # type: ignore[attr-defined]
        return context

    return make


@pytest.fixture
def installed(make_context: MakeContext) -> MakeContext:
    """Like make_context, but copied, installed and with its data in place."""

    def make(variant: str | None = None, **options: Any) -> RunContext:
        context = make_context(variant, **options)
        context.create_workspace()
        assert context.run("uv", "sync", "-q", timeout_s=120).returncode == 0
        context.prepare_data()
        context.ws.activate("full")
        return context

    return make


@pytest.fixture
def indexed(installed: MakeContext) -> MakeContext:
    """Like installed, but with a finished index of the whole corpus."""

    def make(variant: str | None = None, **options: Any) -> RunContext:
        context = installed(variant, **options)
        assert context.cli("index").returncode == 0
        return context

    return make


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    make_data(tmp_path / "files")
    page = tmp_path / "page"
    page.mkdir()
    (page / "index.html").write_text("<title>Rehearsal</title>")
    return Settings(
        project=make_student(tmp_path / "student"),
        project_name="my-rag",
        data=tmp_path / "files",
        storage=tmp_path / "storage",
        page=page,
        needed_bytes=1,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url="http://localhost:4242") as client:
        yield client


@pytest.fixture
def repo(settings: Settings) -> Repo:
    return Repo.open(settings.database)
