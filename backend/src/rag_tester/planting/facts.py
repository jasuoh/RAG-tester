"""Makes up facts and hides them in new files inside the corpus."""

import ast
import random
import re
from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import BaseModel

from rag_tester.core.corpus import CORPUS_NAME, corpus_files
from rag_tester.core.recall import Source
from rag_tester.core.schemas import MAX_SOURCE, load_dataset
from rag_tester.planting.templates import (
    CODE,
    DOCS,
    MANY_BYTES,
    MENTIONS,
    SYLLABLES,
    Template,
)

Kind = Literal["docs", "code"]
Folders = dict[Kind, list[str]]

PREFIX = f"data/raw/{CORPUS_NAME}/"
COUNTS: dict[Kind, int] = {"docs": 12, "code": 8}
DECOY_FILES: dict[Kind, int] = {"docs": 5, "code": 3}
SUFFIX: dict[Kind, str] = {"docs": ".md", "code": ".py"}
USUAL: dict[Kind, str] = {"docs": "docs", "code": "vllm"}
FILLER_CHARS = 6000
EXTRA_BYTES = 2600


class Fact(BaseModel):
    """One made-up fact. `first` and `last` are the character range of `sentence`."""

    id: str
    kind: Kind
    name: str
    value: str
    sentence: str
    question: str
    reworded: str
    file_path: str
    first: int
    last: int
    many_bytes: bool = False


class Planting(BaseModel):
    """Facts and all new files, by their path inside the project."""

    facts: list[Fact]
    files: dict[str, str]
    decoys: list[str]


def is_hit(fact: Fact, sources: Sequence[Source], k: int = 5) -> bool:
    """Tell whether one of the best k sources covers at least half of the fact.

    Sources over 2000 characters never count, as the moulinette rejects them.
    """
    return any(
        source.last_character_index - source.first_character_index <= MAX_SOURCE
        and _covers(fact, source)
        for source in sources[:k]
    )


def _covers(fact: Fact, source: Source) -> bool:
    shared = min(fact.last, source.last_character_index) - max(
        fact.first, source.first_character_index
    )
    return source.file_path == fact.file_path and 2 * shared >= fact.last - fact.first


def covers_in_bytes(fact: Fact, source: Source, text: str) -> bool:
    """Tell whether a source covers the fact if its range counts bytes."""
    data = text.encode()

    def characters(position: int) -> int:
        return len(data[: max(position, 0)].decode("utf-8", "ignore"))

    return _covers(
        fact,
        Source(
            file_path=source.file_path,
            first_character_index=characters(source.first_character_index),
            last_character_index=characters(source.last_character_index),
        ),
    )


def allowed_folders(corpus: Path, answered: Sequence[Path]) -> Folders:
    """Return the folders where the public answers come from.

    A project may index only what it finds useful, so facts must not go anywhere else.
    """
    folders: dict[Kind, set[str]] = {"docs": set(), "code": set()}
    for dataset in answered:
        for sources in load_dataset(dataset).truth.values():
            for source in sources:
                path = PurePosixPath(source.file_path.removeprefix(PREFIX))
                for kind, suffix in SUFFIX.items():
                    if path.suffix == suffix and len(path.parts) > 1:
                        folders[kind].add(str(path.parent))
    for kind, usual in USUAL.items():
        if not folders[kind]:
            folders[kind] = {
                str(path.parent)
                for path in corpus_files(corpus)
                if path.parts[0] == usual and path.suffix == SUFFIX[kind]
            } or {usual}
    return {kind: sorted(names) for kind, names in folders.items()}


def make_facts(corpus: Path, folders: Folders, rng: random.Random) -> Planting:
    """Invent facts that depend only on the corpus and the random numbers."""
    return _Maker(corpus, folders, rng).make()


def neutral_path(kind: Kind, folders: Folders, rng: random.Random) -> str:
    """Return a path whose name says nothing about the content."""
    folder = rng.choice(folders[kind])
    return f"{PREFIX}{folder}/notes_{rng.randrange(0x1000, 0x10000):04x}{SUFFIX[kind]}"


class _Maker:
    def __init__(self, corpus: Path, folders: Folders, rng: random.Random) -> None:
        self.corpus = corpus
        self.folders = folders
        self.rng = rng
        self.paths = corpus_files(corpus)
        texts = {path: (corpus / path).read_text("utf-8", "replace") for path in self.paths}
        self.texts = texts
        self.known = "\n".join(texts.values()).lower()
        self.files: dict[str, str] = {}

    def make(self) -> Planting:
        facts: list[Fact] = []
        templates_of: dict[Kind, list[Template]] = {"docs": DOCS, "code": CODE}
        for kind, templates in templates_of.items():
            chosen = self.rng.sample(templates, COUNTS[kind])
            special = self.rng.randrange(len(chosen)) if kind == "docs" else None
            facts += [self._fact(kind, t, n == special) for n, t in enumerate(chosen)]
        decoys = [path for kind in COUNTS for path in self._decoys(kind, facts)]
        self.rng.shuffle(facts)
        return Planting(facts=facts, files=self.files, decoys=decoys)

    # --- Words nobody can know ------------------------------------------------

    def _name(self, kind: Kind, noun: str) -> str:
        while True:
            syllables = self.rng.sample(SYLLABLES, self.rng.choice((2, 3)))
            word = "".join(syllables)
            if len(word) > 5 and word not in self.known:
                self.known += f"\n{word}"
                return word.capitalize() + (noun if kind == "code" else f" {noun}")

    def _value(self) -> str:
        while True:
            value = str(self.rng.randint(1100, 98_999))
            if value not in self.known:
                self.known += f"\n{value}"
                return value

    def _path(self, kind: Kind) -> str:
        while True:
            path = neutral_path(kind, self.folders, self.rng)
            if path not in self.files:
                return path

    # --- Files ----------------------------------------------------------------

    def _fact(self, kind: Kind, template: Template, many_bytes: bool) -> Fact:
        name, value = self._name(kind, template.noun), self._value()

        def fill(text: str) -> str:
            return text.replace("{name}", name).replace("{value}", value)

        sentence = fill(template.sentence)
        before, after = self._filler(kind)
        if many_bytes:
            before += self._many_bytes()
        gap = "\n\n\n" if kind == "code" else "\n\n"
        head = gap.join([*before, ""])
        path = self._path(kind)
        self.files[path] = head + sentence + gap + gap.join(after) + "\n"
        return Fact(
            id=f"{self.rng.getrandbits(48):012x}",
            kind=kind,
            name=name,
            value=value,
            sentence=sentence,
            question=fill(template.question),
            reworded=fill(template.reworded),
            file_path=path,
            first=len(head),
            last=len(head) + len(sentence),
            many_bytes=many_bytes,
        )

    def _many_bytes(self) -> list[str]:
        paragraphs: list[str] = []
        while sum(2 * len(p) for p in paragraphs) < EXTRA_BYTES:
            paragraphs.append("".join(self.rng.sample(MANY_BYTES, 3)))
        return paragraphs

    def _filler(self, kind: Kind) -> tuple[list[str], list[str]]:
        """Return real pieces of the corpus to put before and after something."""
        pieces: list[str] = []
        size = 0
        while size < FILLER_CHARS:
            piece = self._piece(kind)
            pieces.append(piece)
            size += len(piece)
        cut = self.rng.randint(1, len(pieces) - 1)
        return pieces[:cut], pieces[cut:]

    def _piece(self, kind: Kind) -> str:
        options = [path for path in self.paths if path.suffix == SUFFIX[kind]]
        for _ in range(200 if options else 0):
            path = self.rng.choice(options)
            pieces = [
                piece for piece in _pieces(kind, self.texts[path]) if 80 <= len(piece) <= 1500
            ]
            if pieces:
                return self.rng.choice(pieces)
        # A corpus without usable text still needs files of a normal size.
        number = self.rng.randrange(10**6)
        if kind == "code":
            return (
                f"def step_{number}(value: int) -> int:\n"
                + "    value += 1\n" * 20
                + ("    return value")
            )
        return f"Paragraph {number} describes nothing in particular. " * 5

    def _decoys(self, kind: Kind, facts: list[Fact]) -> Iterator[str]:
        """Write files that mention the names, or state such facts for other names."""
        own = [fact for fact in facts if fact.kind == kind]
        statements: list[str] = []
        for fact in own:
            mention = self.rng.choice(MENTIONS).replace("{name}", fact.name)
            statements.append(f"# {mention}" if kind == "code" else mention)
            other = self.rng.choice(CODE if kind == "code" else DOCS)
            statements.append(
                other.sentence.replace("{name}", self._name(kind, other.noun)).replace(
                    "{value}", self._value()
                )
            )
        self.rng.shuffle(statements)
        count = DECOY_FILES[kind]
        for n in range(count):
            before, after = self._filler(kind)
            parts = [*before, *after]
            for statement in statements[n::count]:
                parts.insert(self.rng.randint(0, len(parts)), statement)
            path = self._path(kind)
            self.files[path] = ("\n\n\n" if kind == "code" else "\n\n").join(parts) + "\n"
            yield path


def _pieces(kind: Kind, text: str) -> list[str]:
    """Split a real file into paragraphs, or functions and classes."""
    if kind == "docs":
        return [
            piece.strip()
            for piece in re.split(r"\n\s*\n", text)
            if not re.search(r"```|~~~|<|\{|^\s*[#|:]|^ {4}", piece)
        ]
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    pieces = (
        ast.get_source_segment(text, node)
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.ClassDef)
    )
    return [piece for piece in pieces if piece is not None]
