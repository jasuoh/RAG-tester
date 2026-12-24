"""Everything a section needs to test one project."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from rag_tester.core.corpus import DataFiles, find_data, slice_files, small_files
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status
from rag_tester.core.process import CommandResult, run_command, student_env
from rag_tester.core.workspace import Workspace
from rag_tester.planting.facts import Planting
from rag_tester.planting.open_data import OpenData


class SearchBonus(BaseModel):
    search_args: str = ""


class SwitchBonus(BaseModel):
    enabled: bool = False


class HttpBonus(BaseModel):
    command: str = ""
    search_path: str = "/search"
    answer_path: str = "/answer"
    query_field: str = "query"
    k_field: str = "k"


class BonusConfig(BaseModel):
    """The student's own bonus commands, since the subject names none."""

    index_args: str = ""
    semantic: SearchBonus = Field(default_factory=SearchBonus)
    hybrid: SearchBonus = Field(default_factory=SearchBonus)
    incremental: SwitchBonus = Field(default_factory=SwitchBonus)
    caching: SwitchBonus = Field(default_factory=SwitchBonus)
    http: HttpBonus = Field(default_factory=HttpBonus)


class RunConfig(BaseModel):
    """What to test and how."""

    project: Path
    data_roots: list[Path]
    work_dir: Path
    cache_dir: Path
    seed: int
    mode: Mode
    sections: list[Section] = Field(default_factory=lambda: list(Section))
    bonus: BonusConfig = Field(default_factory=BonusConfig)


SHOWN_CHARS = 200


class Planted(BaseModel):
    """The made-up facts and whether they are in the whole corpus or the slice."""

    planting: Planting
    open_data: OpenData
    where: str
    ran: CommandResult


class RunContext:
    """The project's private copy and the tools to run it."""

    def __init__(
        self,
        config: RunConfig,
        emit: Callable[[Event], None] = lambda event: None,
        cancel: threading.Event | None = None,
    ) -> None:
        self.config = config
        self.emit = emit
        self.cancel = cancel or threading.Event()
        self.data: DataFiles = find_data(config.data_roots)
        self.first_index_s: float | None = None
        self.small_index_s: float | None = None
        self.planted: Planted | None = None
        self._ws: Workspace | None = None

    @property
    def ws(self) -> Workspace:
        if self._ws is None:
            raise RuntimeError("the project has not been copied yet")
        return self._ws

    def create_workspace(self) -> None:
        """Copy the project. Raises ProjectError if that is impossible."""
        self._ws = Workspace.create(self.config.project, self.config.work_dir)

    def prepare_data(self) -> None:
        """Put the corpus and datasets next to the project."""
        corpus = self.data.corpus
        if corpus is None:
            return
        self.ws.add_data("full", corpus, self.data)
        self.ws.add_data("slice", corpus, self.data, slice_files(corpus, self.config.seed))
        self.ws.add_data("small", corpus, self.data, small_files(corpus, self.config.seed))

    def run(self, *argv: str, timeout_s: float, timed: bool = False) -> CommandResult:
        """Run any command in the project; `timed` asks the page to hold still."""
        self.emit(Event(kind="output", payload={"command": list(argv)}))
        if timed:
            self.emit(Event(kind="timing", payload={"active": True}))
        try:
            return run_command(
                argv,
                self.ws.root,
                timeout_s,
                student_env(self.config.cache_dir),
                on_output=lambda text: self.emit(Event(kind="output", payload={"text": text})),
                cancel=self.cancel,
            )
        finally:
            if timed:
                self.emit(Event(kind="timing", payload={"active": False}))

    def cli(
        self, command: str, *args: str, timeout_s: float = 60, timed: bool = False
    ) -> CommandResult:
        """Run one of the project's commands the way the subject does."""
        argv = ("uv", "run", "python", "-m", "src", command, *args)
        return self.run(*argv, timeout_s=timeout_s, timed=timed)

    def result(
        self,
        id: str,
        title: str,
        status: Status,
        *,
        ran: CommandResult | None = None,
        **fields: Any,
    ) -> CheckResult:
        """Build a result whose section is the first part of its id."""
        if ran is not None:
            fields = {
                "command": [_shorten(part) for part in ran.argv],
                "output": ran.output,
                "duration_s": ran.duration_s,
                **fields,
            }
        section = Section(id.split(".")[0])
        return CheckResult(id=id, section=section, title=title, status=status, **fields)


def _shorten(part: str) -> str:
    if len(part) <= SHOWN_CHARS:
        return part
    return f"{part[:60]}... ({len(part)} characters)"
