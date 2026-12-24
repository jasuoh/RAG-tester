"""A private copy of the student's project."""

import os
import shutil
import subprocess
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from rag_tester.core.corpus import CORPUS_NAME, DATASETS, DataFiles


class ProjectError(Exception):
    """The project cannot be tested; the message tells the student why."""


def _git(work_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git without writing to the project and without trusting its owner."""
    config = work_dir / "gitconfig"
    config.write_text("[safe]\n\tdirectory = *\n")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env |= {
        "GIT_CONFIG_GLOBAL": str(config),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
    }
    return subprocess.run(
        ["git", *args], env=env, capture_output=True, text=True, errors="replace", check=False
    )


class ProjectInfo(BaseModel):
    """The commit that would be tested."""

    commit: str
    committed_at: datetime
    uncommitted: list[str]


def describe_project(project: Path, work_dir: Path) -> ProjectInfo:
    """Look at the project without changing it. Raises ProjectError if it cannot be tested."""
    if not project.is_dir():
        raise ProjectError(f"{project} was not found.")
    work_dir.mkdir(parents=True, exist_ok=True)
    git = ("-C", str(project))
    prefix = _git(work_dir, *git, "rev-parse", "--show-prefix")
    if prefix.returncode != 0 or prefix.stdout.strip():
        raise ProjectError(
            "This folder is not a git repository. Choose the folder that holds .git, "
            "or run git init and commit your project."
        )
    head = _git(work_dir, *git, "log", "-1", "--format=%H %cI", "HEAD")
    if head.returncode != 0:
        raise ProjectError("This repository has no commit yet. Commit your project first.")
    commit, committed_at = head.stdout.split()
    status = _git(work_dir, *git, "status", "--porcelain", "-z", "--no-renames")
    return ProjectInfo(
        commit=commit,
        committed_at=datetime.fromisoformat(committed_at),
        uncommitted=[
            entry[3:]
            for entry in status.stdout.split("\0")
            # A new link, such as data on goinfre, is not work somebody forgot.
            if entry and not (entry.startswith("??") and (project / entry[3:]).is_symlink())
        ],
    )


def _empty(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)


class Workspace:
    """A clone of the last commit whose `data/` folder can be switched."""

    def __init__(self, base: Path, commit: str, uncommitted: list[str]) -> None:
        self.root = base / "project"
        self.commit = commit
        self.uncommitted = uncommitted
        self._stored = base / "data"
        self._active: str | None = None

    @classmethod
    def create(cls, project: Path, work_dir: Path) -> "Workspace":
        """Clone the last commit into an empty work folder."""
        info = describe_project(project, work_dir)
        _empty(work_dir)
        workspace = cls(work_dir, info.commit, info.uncommitted)
        cloned = _git(
            work_dir, "clone", "-q", "--no-hardlinks", "--", str(project), str(workspace.root)
        )
        if cloned.returncode != 0:
            raise ProjectError(f"The last commit cannot be cloned: {cloned.stderr.strip()}")
        workspace._stored.mkdir()
        committed = workspace.root / "data"
        if committed.is_symlink():
            # It leads out of the copy. The files behind it are found in the original.
            committed.unlink()
        elif committed.is_dir():
            committed.rename(work_dir / "committed-data")
        return workspace

    @property
    def active(self) -> str | None:
        """The name of the prepared folder that is `data/` now."""
        return self._active

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def corpus(self) -> Path:
        return self.data / "raw" / CORPUS_NAME

    @property
    def processed(self) -> Path:
        return self.data / "processed"

    def add_data(
        self, name: str, corpus: Path, files: DataFiles, only: Sequence[Path] | None = None
    ) -> None:
        """Prepare a `data/` folder with the whole corpus or only some of its files."""
        target = self._stored / name
        committed = self._stored.parent / "committed-data"
        if committed.is_dir():
            shutil.copytree(
                committed, target, symlinks=True, ignore=shutil.ignore_patterns("raw", "processed")
            )
        raw = target / "raw" / CORPUS_NAME
        if only is None:
            shutil.copytree(corpus, raw, symlinks=True)
        else:
            for path in only:
                (raw / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(corpus / path, raw / path)
        for (folder, file), field in DATASETS.items():
            source: Path | None = getattr(files, field)
            (target / "datasets" / folder).mkdir(parents=True, exist_ok=True)
            if source is not None:
                shutil.copyfile(source, target / "datasets" / folder / file)
        (target / "processed").mkdir(exist_ok=True)

    def activate(self, name: str) -> None:
        """Make a prepared folder the project's `data/`, keeping the other one's index."""
        if name == self._active:
            return
        if self._active is not None:
            self.data.rename(self._stored / self._active)
            self._active = None
        (self._stored / name).rename(self.data)
        self._active = name

    def reset_index(self) -> None:
        """Delete the index, as before a first run."""
        _empty(self.processed)

    @contextmanager
    def index_copy(self) -> Iterator[None]:
        """Undo every change to `data/` afterwards."""
        saved = self._stored / "saved-copy"
        shutil.copytree(self.data, saved, symlinks=True)
        try:
            yield
        finally:
            shutil.rmtree(self.data, ignore_errors=True)
            saved.rename(self.data)
