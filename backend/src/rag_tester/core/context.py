"""Everything a section needs to test one project."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from rag_tester.core.bonus import BonusConfig
from rag_tester.core.corpus import DataFiles, find_data, slice_files, small_files
from rag_tester.core.corpus_download import download_corpus
from rag_tester.core.disk import DiskFull, says_disk_full
from rag_tester.core.models import CheckResult, Event, Mode, Section, Status
from rag_tester.core.process import CommandResult, run_command, student_env
from rag_tester.core.workspace import Workspace
from rag_tester.planting.facts import Planting
from rag_tester.planting.open_data import OpenData


class RunConfig(BaseModel):
    """What to test and how."""

    project: Path
    project_name: str = ""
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
        self.full_indexes = 0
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

    def ensure_corpus(self) -> bool:
        """Download the corpus if the student has no copy."""
        if self.data.corpus is None:
            self.emit(Event(kind="output", payload={"command": ["Downloading vLLM 0.10.1"]}))
            self.data.corpus = download_corpus(self.config.cache_dir)
        return self.data.corpus is not None

    def prepare_data(self, *names: str) -> None:
        """Put the corpus and datasets next to the project, in all sizes or only some."""
        corpus = self.data.corpus
        if corpus is None:
            return
        files = {
            "full": None,
            "slice": slice_files(corpus, self.config.seed),
            "small": small_files(corpus, self.config.seed),
        }
        for name in names or files:
            self.ws.add_data(name, corpus, self.data, files[name])

    def run(self, *argv: str, timeout_s: float, timed: bool = False) -> CommandResult:
        """Run any command in the project; `timed` asks the page to hold still."""
        self.emit(Event(kind="output", payload={"command": list(argv)}))
        if timed:
            self.emit(Event(kind="timing", payload={"active": True}))
        try:
            ran = run_command(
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
        if ran.returncode != 0 and says_disk_full(ran.output):
            raise DiskFull
        return ran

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
