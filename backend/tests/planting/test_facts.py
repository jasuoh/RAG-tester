import ast
import random
import re
import shutil
from pathlib import Path

import pytest

from fixtures import make_data
from rag_tester.core.corpus import corpus_files, find_data
from rag_tester.core.recall import Source
from rag_tester.planting.facts import (
    Fact,
    Folders,
    Planting,
    allowed_folders,
    covers_in_bytes,
    is_hit,
    make_facts,
)
from rag_tester.planting.templates import CODE, DOCS, Template

COMMON = re.findall(
    r"\w+",
    """
    a after an and any are as at be before big by can class did do does each every exactly
    for from get gets had has have how if in into is it its itself last long many may more
    most much must no not of on once one only or out per so than that the them then there
    these this to until up use used was we what when where which while who will with without
    you your def int self none return init
    """,
)


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    make_data(tmp_path)
    return tmp_path / "vllm-0.10.1"


@pytest.fixture
def folders(corpus: Path) -> Folders:
    data = find_data([corpus.parent])
    assert data.docs_answered and data.code_answered
    return allowed_folders(corpus, [data.docs_answered, data.code_answered])


@pytest.fixture
def planting(corpus: Path, folders: Folders) -> Planting:
    return make_facts(corpus, folders, random.Random(1))


def test_counts(planting: Planting) -> None:
    kinds = [fact.kind for fact in planting.facts]
    assert (kinds.count("docs"), kinds.count("code")) == (12, 8)
    assert [f.kind for f in planting.facts if f.many_bytes] == ["docs"]
    assert len({fact.name for fact in planting.facts}) == 20
    assert len({fact.file_path for fact in planting.facts}) == 20


def test_seed_decides(corpus: Path, folders: Folders, planting: Planting) -> None:
    assert make_facts(corpus, folders, random.Random(1)) == planting
    other = make_facts(corpus, folders, random.Random(2))
    assert not {f.name for f in other.facts} & {f.name for f in planting.facts}


def test_names_and_values_absent_from_corpus(corpus: Path, planting: Planting) -> None:
    text = "\n".join((corpus / path).read_text() for path in corpus_files(corpus)).lower()
    for fact in planting.facts:
        assert fact.name.lower().split()[0] not in text
        assert fact.value not in text


def test_range_is_exactly_the_sentence(planting: Planting) -> None:
    for fact in planting.facts:
        text = planting.files[fact.file_path]
        assert text[fact.first : fact.last] == fact.sentence
        assert fact.name in fact.sentence and fact.value in fact.sentence
        assert text.count(fact.value) == 1
        assert 4500 < len(text) < 9500


def test_facts_are_not_always_at_the_same_place(planting: Planting) -> None:
    places = [fact.first / len(planting.files[fact.file_path]) for fact in planting.facts]
    assert max(places) - min(places) > 0.4


def test_python_files_parse(planting: Planting) -> None:
    files = [text for path, text in planting.files.items() if path.endswith(".py")]
    assert len(files) > 8
    for text in files:
        ast.parse(text)


def test_path_reveals_nothing(planting: Planting) -> None:
    for fact in planting.facts:
        assert re.fullmatch(r"notes_[0-9a-f]{4}\.(md|py)", Path(fact.file_path).name)


def test_decoys_never_contain_the_value(planting: Planting) -> None:
    decoys = "\n".join(planting.files[path] for path in planting.decoys)
    for fact in planting.facts:
        assert fact.name in decoys
        assert fact.value not in decoys


def test_many_bytes_file_shifts_byte_offsets_away(planting: Planting) -> None:
    fact = next(fact for fact in planting.facts if fact.many_bytes)
    before = planting.files[fact.file_path][: fact.first]
    assert len(before.encode()) - len(before) > 2000


def test_new_files_do_not_replace_real_ones(corpus: Path, planting: Planting) -> None:
    root = corpus.parent.parent
    assert not any((root / path).exists() for path in planting.files)
    assert all(path.startswith("data/raw/vllm-0.10.1/") for path in planting.files)


def stems(text: str, name: str) -> set[str]:
    words = re.findall(r"[a-z]+", re.sub(r"[_\d]", " ", text.replace(name, " ")).lower())
    return {word[:5] for word in words if word not in COMMON}


@pytest.mark.parametrize("template", [*DOCS, *CODE], ids=lambda t: t.question[:40])
def test_reworded_shares_only_the_name(template: Template) -> None:
    name = "Zorvex"
    sentence, question, reworded = (
        text.replace("{name}", name).replace("{value}", "4817")
        for text in (template.sentence, template.question, template.reworded)
    )
    assert name in question and name in reworded and "4817" not in question + reworded
    assert not stems(reworded, name) & stems(sentence, name)
    assert not stems(reworded, name) & stems(question, name)
    assert stems(question, name) & stems(sentence, name)


def test_there_are_enough_templates() -> None:
    assert len(DOCS) >= 10 and len(CODE) >= 10


def test_only_folders_with_real_sources(corpus: Path, folders: Folders) -> None:
    (corpus / "tests").mkdir(exist_ok=True)
    (corpus / "tests/test_a.py").write_text("A = 1")
    (corpus / ".github").mkdir(exist_ok=True)
    (corpus / ".github/a.md").write_text("Hello")
    planting = make_facts(corpus, folders, random.Random(3))
    parts = {Path(path).parts[3] for path in planting.files}
    assert parts <= {"docs", "vllm"}


def test_folders_without_public_answers(corpus: Path) -> None:
    (corpus / "tests").mkdir(exist_ok=True)
    (corpus / "tests/test_a.py").write_text("A = 1")
    folders = allowed_folders(corpus, [])
    assert folders["docs"] and all(f.split("/")[0] == "docs" for f in folders["docs"])
    assert folders["code"] and all(f.split("/")[0] == "vllm" for f in folders["code"])


def test_corpus_without_the_usual_folders(corpus: Path) -> None:
    shutil.rmtree(corpus / "docs")
    shutil.rmtree(corpus / "vllm")
    (corpus / "docs").mkdir()
    (corpus / "docs/a.md").write_text("Hello")
    planting = make_facts(corpus, allowed_folders(corpus, []), random.Random(3))
    assert len(planting.facts) == 20


def fact() -> Fact:
    return Fact(
        id="1",
        kind="docs",
        name="Zorvex",
        value="4817",
        sentence="x" * 100,
        question="?",
        reworded="?",
        file_path="a.md",
        first=1000,
        last=1100,
        many_bytes=False,
    )


def test_ranges_in_bytes_are_recognised() -> None:
    text = "ä" * 1000 + "x" * 1000
    assert covers_in_bytes(fact(), source(1000, 2100), text)
    assert covers_in_bytes(fact(), source(2000, 2100), text)
    assert not covers_in_bytes(fact(), source(1000, 1100), text)


def source(first: int, last: int, file: str = "a.md") -> Source:
    return Source(file_path=file, first_character_index=first, last_character_index=last)


@pytest.mark.parametrize(
    ("sources", "hit"),
    [
        ([source(0, 2000)], True),
        ([source(0, 1050)], True),
        ([source(0, 1049)], False),
        ([source(1050, 3000)], True),
        ([source(0, 2000, "b.md")], False),
        ([source(0, 9)] * 4 + [source(0, 2000)], True),
        ([source(0, 9)] * 5 + [source(0, 2000)], False),
        ([source(0, 2001)], False),
        ([], False),
    ],
)
def test_half_covered_is_a_hit(sources: list[Source], hit: bool) -> None:
    assert is_hit(fact(), sources) == hit
