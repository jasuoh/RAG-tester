"""Chunking, indexing, ranking and answering."""

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from tqdm import tqdm

from .models import Chunk, Index, IndexedFile, MinimalSource

RAW = Path("data/raw")
INDEX_FILE = Path("data/processed/index.json")
CACHE_FILE = Path("data/processed/queries.json")
MAX_SIZE = 2000
# The subject's model. Answers here are extracted, so tests need no download.
DEFAULT_MODEL = "Qwen/Qwen3-0.6B"
BOUNDARIES = {
    ".py": re.compile(r"^(?=(?:async def|def|class|@)\b)", re.MULTILINE),
    ".md": re.compile(r"^(?=#{1,6} )", re.MULTILINE),
}
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+|\d+")
SENTENCE = re.compile(r"[^\n.]+(?:\.\d+[^\n.]*)*\.?")
COMMON = frozenset(
    "a an and are at by do does for from how in is it many much of on or "
    "the to what when which with".split()
)


class RagError(Exception):
    """A problem the user can fix."""


def words(text: str) -> list[str]:
    """Split text and identifiers into lower-case words."""
    found = (word.lower() for word in WORD.findall(text))
    return [word for word in found if word not in COMMON]


def write(path: Path, text: str) -> None:
    """Write a file so that an interruption never leaves half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def read(path: Path) -> str:
    """Read a corpus file."""
    return path.read_text(encoding="utf-8", errors="replace")


def split(text: str, suffix: str, size: int) -> list[tuple[int, int]]:
    """Cut text at definitions or headings into ranges up to a size."""
    starts = [m.start() for m in BOUNDARIES[suffix].finditer(text)]
    edges = sorted({0, *starts, len(text)})
    ranges: list[tuple[int, int]] = []
    for first, last in zip(edges, edges[1:]):
        if ranges and last - ranges[-1][0] <= size:
            ranges[-1] = (ranges[-1][0], last)
            continue
        ranges += [
            (start, min(start + size, last))
            for start in range(first, last, size)
        ]
    return ranges


def chunk_file(path: Path, size: int) -> list[Chunk]:
    """Cut one file into chunks."""
    text = read(path)
    return [
        Chunk(
            file_path=path.as_posix(),
            first_character_index=first,
            last_character_index=last,
            words=words(text[first:last]),
        )
        for first, last in split(text, path.suffix, size)
    ]


def build_index(max_chunk_size: int) -> int:
    """Index new and changed files; return how many were chunked."""
    if isinstance(max_chunk_size, bool) or not isinstance(max_chunk_size, int):
        raise RagError("max_chunk_size must be a whole number")
    if not 1 <= max_chunk_size <= MAX_SIZE:
        raise RagError(f"max_chunk_size must be from 1 to {MAX_SIZE}")
    paths = sorted(
        p for p in RAW.rglob("*") if p.suffix in BOUNDARIES and p.is_file()
    )
    if not paths:
        raise RagError(f"no Python or Markdown files in {RAW}")
    size = max_chunk_size
    known: dict[str, IndexedFile] = {}
    try:
        old = load_index()
        known = old.files if old.max_chunk_size == max_chunk_size else {}
    except (OSError, ValueError, RagError):
        pass
    files: dict[str, IndexedFile] = {}
    changed = 0
    for path in tqdm(paths, desc="Indexing"):
        name = path.as_posix()
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if name in known and known[name].digest == digest:
                files[name] = known[name]
                continue
            files[name] = IndexedFile(
                digest=digest, chunks=chunk_file(path, size)
            )
            changed += 1
        except OSError as error:
            print(f"Skipped {name}: {error}")
    index = Index(max_chunk_size=max_chunk_size, files=files)
    write(INDEX_FILE, index.model_dump_json())
    return changed


def load_index() -> Index:
    """Load the saved index."""
    if not INDEX_FILE.is_file():
        raise RagError("no index found, run the index command first")
    return Index.model_validate_json(INDEX_FILE.read_text(encoding="utf-8"))


class Searcher:
    """Ranks the chunks of the saved index."""

    def __init__(self) -> None:
        """Load the index and the query cache."""
        index = load_index()
        digests = [f"{n}:{f.digest}" for n, f in index.files.items()]
        self.version = hashlib.sha256(
            f"{index.max_chunk_size}{digests}".encode()
        ).hexdigest()
        self.chunks = [c for f in index.files.values() for c in f.chunks]
        self.cache: dict[str, list[int]] = {}
        try:
            self.cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        self.postings: dict[str, dict[int, int]] = {}
        for number, chunk in enumerate(self.chunks):
            for word, count in Counter(chunk.words).items():
                self.postings.setdefault(word, {})[number] = count
        total = sum(len(chunk.words) for chunk in self.chunks)
        self.average = total / max(len(self.chunks), 1) or 1.0
        concepts = Path(__file__).with_name("concepts.json")
        self.concepts: dict[str, str] = json.loads(concepts.read_text())

    def lexical(self, question: str) -> list[int]:
        """Rank with BM25."""
        scores: Counter[int] = Counter()
        for word in set(words(question)):
            found = self.postings.get(word, {})
            rarity = math.log(
                1 + (len(self.chunks) - len(found) + 0.5) / (len(found) + 0.5)
            )
            for number, count in found.items():
                length = len(self.chunks[number].words) / self.average
                gain = count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length))
                scores[number] += rarity * gain  # type: ignore[assignment]
        return [number for number, _ in scores.most_common(200)]

    def semantic(self, question: str) -> list[int]:
        """Rank by shared meaning, using a small word list."""
        wanted = {self.concepts.get(w) for w in words(question)} - {None}
        scores: Counter[int] = Counter()
        for word, concept in self.concepts.items():
            if concept in wanted:
                for number in self.postings.get(word, {}):
                    scores[number] += 1
        ranked = [number for number, _ in scores.most_common(200)]
        return ranked or self.lexical(question)

    def rank(self, question: str, method: str) -> list[int]:
        """Rank with the chosen method."""
        if method == "lexical":
            return self.lexical(question)
        if method == "semantic":
            return self.semantic(question)
        if method != "hybrid":
            raise RagError("method must be lexical, semantic or hybrid")
        scores: dict[int, float] = {}
        for ranking in (self.lexical(question), self.semantic(question)):
            for place, number in enumerate(ranking):
                scores[number] = scores.get(number, 0) + 1 / (60 + place)
        return sorted(scores, key=lambda number: -scores[number])

    def search(self, question: str, k: int, method: str = "lexical"
               ) -> list[MinimalSource]:
        """Return the best sources for a question."""
        if isinstance(k, bool) or not isinstance(k, int) or k < 0:
            raise RagError("k must be a whole number, 0 or more")
        if k == 0:
            return []
        key = f"{self.version}|{method}|{question}"
        if key not in self.cache:
            self.cache[key] = self.rank(question, method)
        numbers = self.cache[key][:k]
        return [
            MinimalSource(
                file_path=self.chunks[n].file_path,
                first_character_index=self.chunks[n].first_character_index,
                last_character_index=self.chunks[n].last_character_index,
            )
            for n in numbers
        ]

    def save_cache(self) -> None:
        """Keep ranked questions for the next start."""
        try:
            write(CACHE_FILE, json.dumps(self.cache))
        except (OSError, ValueError) as error:
            print(f"Query cache not saved: {error}")


def answer(question: str, sources: list[MinimalSource]) -> str:
    """Return the sentence that shares the most words with the question."""
    wanted = set(words(question))
    best, best_score = "", 0.0
    for place, source in enumerate(sources):
        path = Path(source.file_path)
        if not path.is_file():
            continue
        text = read(path)[
            source.first_character_index:source.last_character_index
        ]
        for sentence in SENTENCE.findall(text):
            shared = len(wanted & set(words(sentence)))
            score = shared - place * 0.1
            if score > best_score:
                best, best_score = sentence.strip(), score
    return best or "The sources do not answer this question."
