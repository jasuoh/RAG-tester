import json
import random
from collections import Counter

import pytest

from fixtures import FIXTURES
from rag_tester.planting.semantic_pairs import PAIRS, Pair, semantic_facts
from wordstems import stems

FOLDERS = {"docs": ["docs/a", "docs/b"], "code": ["vllm"]}


@pytest.mark.parametrize("pair", PAIRS, ids=lambda pair: pair.question)
def test_pairs_share_no_stem(pair: Pair) -> None:
    assert not stems(pair.question) & stems(f"{pair.fact} {pair.more}")
    assert "{n}" in pair.fact


def test_eight_subjects() -> None:
    subjects = Counter(pair.subject for pair in PAIRS)
    assert len(PAIRS) >= 16 and len(subjects) == 8


def test_facts() -> None:
    planting = semantic_facts(FOLDERS, random.Random(1))  # type: ignore[arg-type]
    assert len(planting.facts) == 8 and len({fact.name for fact in planting.facts}) == 8
    assert len(planting.files) == len(PAIRS)
    for fact in planting.facts:
        text = planting.files[fact.file_path]
        assert text[fact.first : fact.last] == fact.sentence and len(text) < 800
        assert fact.value in fact.sentence


def test_fake_project_knows_the_words() -> None:
    concepts = json.loads((FIXTURES / "student/src/concepts.json").read_text())
    assert len(concepts) > 80
