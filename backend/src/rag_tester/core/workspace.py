"""A private copy of the student's project."""

import os
import shutil
import subprocess
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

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
        if not project.is_dir():
            raise ProjectError(f"{project} was not found.")
        _empty(work_dir)
        git = ("-C", str(project))
        prefix = _git(work_dir, *git, "rev-parse", "--show-prefix")
        head = _git(work_dir, *git, "rev-parse", "--verify", "HEAD^{commit}")
        if prefix.returncode != 0 or prefix.stdout.strip():
            raise ProjectError(
                "This folder is not a git repository. Choose the folder that holds .git, "
                "or run git init and commit your project."
            )
        if head.returncode != 0:
            raise ProjectError("This repository has no commit yet. Commit your project first.")
        status = _git(work_dir, *git, "status", "--porcelain", "-z", "--no-renames")
        uncommitted = [entry[3:] for entry in status.stdout.split("\0") if entry]
        workspace = cls(work_dir, head.stdout.strip(), uncommitted)
        cloned = _git(
            work_dir, "clone", "-q", "--no-hardlinks", "--", str(project), str(workspace.root)
        )
        if cloned.returncode != 0:
            raise ProjectError(f"The last commit cannot be cloned: {cloned.stderr.strip()}")
        workspace._stored.mkdir()
        committed = workspace.root / "data"
        if committed.is_dir():
            committed.rename(work_dir / "committed-data")
        return workspace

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
