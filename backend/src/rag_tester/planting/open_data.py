"""Human-written questions from two open datasets.

SQuAD 2.0 (CC BY-SA 4.0) asks about Wikipedia articles, CoSQA (C-UDA) pairs real web
searches with Python functions.
"""

import ast
import json
import random
import warnings
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from rag_tester.core.downloads import Download, DownloadError, fetch
from rag_tester.core.schemas import MAX_SOURCE
from rag_tester.planting.facts import Folders, Kind, neutral_path

GITHUB = "https://raw.githubusercontent.com"
SQUAD = Download(
    url=f"{GITHUB}/rajpurkar/SQuAD-explorer/eee5fdbf62f8613a7812b03419e6b29617b74fd1"
    "/dataset/dev-v2.0.json",
    sha256="80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8",
)
COSQA = Download(
    url=f"{GITHUB}/Jun-jie-Huang/CoCLR/14ebcacf9e9bc3e7109102632bc63047876f27d2"
    "/data/search/cosqa-retrieval-dev-500.json",
    sha256="ccdfffee7ae1f1cf1a0406566a61c984f4fbce678c8ea108eedd03d11bff9518",
)
ARTICLES = 5
QUESTIONS = 50
FUNCTIONS_PER_FILE = 10


class OpenItem(BaseModel):
    """One question and the range that answers it."""

    id: str
    source: Literal["squad", "cosqa"]
    question: str
    file_path: str
    first: int
    last: int
    answer: str


class OpenData(BaseModel):
    """New files with their questions, or the reason why there are none."""

    items: list[OpenItem] = []
    files: dict[str, str] = {}
    problem: str = ""


def load_open_data(cache_dir: Path, folders: Folders, rng: random.Random) -> OpenData:
    """Download both sets if needed and pick questions."""
    cache = cache_dir / "downloads"
    try:
        return pick_items(fetch(SQUAD, cache), fetch(COSQA, cache), folders, rng)
    except DownloadError as error:
        return OpenData(problem=str(error))


def pick_items(squad: Path, cosqa: Path, folders: Folders, rng: random.Random) -> OpenData:
    """Choose articles and questions, and write them as corpus files."""
    files: dict[str, str] = {}

    def add(kind: Kind, text: str) -> str:
        path = neutral_path(kind, folders, rng)
        while path in files:
            path = neutral_path(kind, folders, rng)
        files[path] = text
        return path

    wiki: list[OpenItem] = []
    for article in rng.sample(json.loads(squad.read_bytes())["data"], ARTICLES):
        text = f"# {article['title'].replace('_', ' ')}"
        found: list[tuple[str, str, int]] = []
        for paragraph in article["paragraphs"]:
            start = len(text) + 2
            text += f"\n\n{paragraph['context']}"
            found += [
                (qa["question"], qa["answers"][0]["text"], start + qa["answers"][0]["answer_start"])
                for qa in paragraph["qas"]
                if qa["answers"]
            ]
        path = add("docs", text + "\n")
        wiki += [
            _item("squad", question, path, first, answer, rng) for question, answer, first in found
        ]

    functions: dict[str, str] = {}
    for row in json.loads(cosqa.read_bytes()):
        code = row["code"].strip()
        if len(code) <= MAX_SOURCE and _parses(code):
            functions.setdefault(code, row["doc"])
    code_items: list[OpenItem] = []
    rows = list(functions.items())
    rng.shuffle(rows)
    for n in range(0, len(rows), FUNCTIONS_PER_FILE):
        group = rows[n : n + FUNCTIONS_PER_FILE]
        path = add("code", "\n\n\n".join(code for code, _ in group) + "\n")
        first = 0
        for code, question in group:
            code_items.append(_item("cosqa", question, path, first, code, rng))
            first += len(code) + 3

    picked = [
        item
        for items in (wiki, code_items)
        for item in rng.sample(items, min(QUESTIONS, len(items)))
    ]
    return OpenData(items=picked, files=files)


def _item(
    source: Literal["squad", "cosqa"],
    question: str,
    path: str,
    first: int,
    answer: str,
    rng: random.Random,
) -> OpenItem:
    return OpenItem(
        id=f"{rng.getrandbits(48):012x}",
        source=source,
        question=question.strip(),
        file_path=path,
        first=first,
        last=first + len(answer),
        answer=answer,
    )


def _parses(code: str) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return True
