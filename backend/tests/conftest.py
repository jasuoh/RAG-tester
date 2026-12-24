from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fixtures import make_data, make_student
from rag_tester.api.main import Settings, create_app
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.models import Event, Mode
from rag_tester.store.repo import Repo

CACHE = Path.home() / ".cache/rag-tester-tests"

MakeContext = Callable[..., RunContext]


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
