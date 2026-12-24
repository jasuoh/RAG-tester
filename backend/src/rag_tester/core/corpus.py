"""Finds 42's files and picks the small slice of the corpus."""

import os
from collections.abc import Iterator, Sequence
from pathlib import Path

from pydantic import BaseModel

from rag_tester.core.seeds import rng_for

CORPUS_NAME = "vllm-0.10.1"
MOULINETTES = ("moulinette-ubuntu", "moulinette")
SUFFIXES = frozenset({".py", ".md"})
SKIPPED_FOLDERS = frozenset(
    {".git", ".venv", "venv", "node_modules", "__pycache__", ".mypy_cache", "output", "processed"}
)
DATASETS = {
    ("UnansweredQuestions", "dataset_docs_public.json"): "docs_unanswered",
    ("AnsweredQuestions", "dataset_docs_public.json"): "docs_answered",
    ("UnansweredQuestions", "dataset_code_public.json"): "code_unanswered",
    ("AnsweredQuestions", "dataset_code_public.json"): "code_answered",
}


class DataFiles(BaseModel):
    """Files that 42 hands out. None means not found."""

    corpus: Path | None = None
    docs_unanswered: Path | None = None
    docs_answered: Path | None = None
    code_unanswered: Path | None = None
    code_answered: Path | None = None
    moulinette: Path | None = None


def _walk(root: Path) -> Iterator[tuple[Path, list[str], list[str]]]:
    """Walk a folder through links, but never twice into the same place."""
    seen: set[str] = set()
    for folder, folders, files in os.walk(root, followlinks=True):
        real = os.path.realpath(folder)
        if real in seen:
            folders.clear()
            continue
        seen.add(real)
        folders[:] = sorted(name for name in folders if name not in SKIPPED_FOLDERS)
        yield Path(folder), folders, sorted(files)


def broken_links(root: Path, depth: int = 4) -> list[str]:
    """Return links that lead nowhere, such as data on a wiped goinfre."""
    found = []
    for folder, folders, files in os.walk(root):
        here = Path(folder)
        names = [*folders, *files]
        found += [
            str((here / name).relative_to(root)) for name in names if _leads_nowhere(here / name)
        ]
        deep = len(here.relative_to(root).parts) + 1 >= depth
        folders[:] = [] if deep else [name for name in folders if name not in SKIPPED_FOLDERS]
    return sorted(found)


def _leads_nowhere(path: Path) -> bool:
    return path.is_symlink() and not path.exists()


def corpus_files(corpus: Path) -> list[Path]:
    """Return all Python and Markdown files, relative to the corpus."""
    return sorted(
        path.relative_to(corpus)
        for path in corpus.rglob("*")
        if path.suffix in SUFFIXES and path.is_file()
    )


def _find_in(root: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for folder, folders, files in _walk(root):
        # Unpacking the zip may put the corpus into a folder of the same name.
        if folder.name == CORPUS_NAME and CORPUS_NAME not in folders:
            folders.clear()
            if corpus_files(folder):
                found.setdefault("corpus", folder)
            continue
        for name in files:
            field = DATASETS.get((folder.name, name))
            if field is not None:
                found.setdefault(field, folder / name)
            elif name in MOULINETTES:
                found.setdefault("moulinette", folder / name)
    return found


def find_data(roots: Sequence[Path]) -> DataFiles:
    """Look for 42's files by name; earlier folders win."""
    found: dict[str, Path] = {}
    for root in roots:
        found = _find_in(root) | found
    return DataFiles.model_validate(found)


def slice_files(corpus: Path, seed: int, count: int = 300) -> list[Path]:
    """Pick files for quick indexing from the folders every project should index."""
    files = [path for path in corpus_files(corpus) if path.parts[0] in ("docs", "vllm")]
    return sorted(rng_for(seed, "slice").sample(files, min(count, len(files))))


def small_files(corpus: Path, seed: int, count: int = 40, max_bytes: int = 10_000) -> list[Path]:
    """Pick a few short files for checks that index again and again.

    Half are Markdown and half Python, so that no kind is missing.
    """
    usual = [path for path in corpus_files(corpus) if path.parts[0] in ("docs", "vllm")]
    short = [path for path in usual if 500 <= (corpus / path).stat().st_size <= max_bytes]
    chosen: list[Path] = []
    for suffix in (".md", ".py"):
        files = [path for path in short if path.suffix == suffix]
        chosen += rng_for(seed, f"small{suffix}").sample(files, min(count // 2, len(files)))
    return sorted(chosen)
