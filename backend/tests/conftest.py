from collections.abc import Callable
from pathlib import Path

import pytest

from fixtures import make_data, make_student
from rag_tester.core.context import RunConfig, RunContext
from rag_tester.core.models import Event, Mode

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
