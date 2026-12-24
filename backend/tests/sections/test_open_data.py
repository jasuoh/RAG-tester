import hashlib
import json
from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from open_samples import cosqa_rows, squad_articles
from rag_tester.core.downloads import Download
from rag_tester.core.models import Section, Status
from rag_tester.planting import open_data as sets
from rag_tester.sections.open_data import open_data
from rag_tester.sections.planted import planted


@pytest.fixture
def samples(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, content in (("SQUAD", squad_articles()), ("COSQA", cosqa_rows())):
        file = tmp_path / f"{name}.json"
        file.write_text(json.dumps(content))
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        monkeypatch.setattr(sets, name, Download(url=file.as_uri(), sha256=digest))


@pytest.mark.usefixtures("samples")
def test_scores(indexed: MakeContext) -> None:
    context = indexed()
    assert by_id(planted(context))["planted.exact"].status == Status.PASS
    context.ws.activate("small")  # as the edge cases and fuzzing leave it
    results = by_id(open_data(context))
    assert list(results) == ["open_data.squad", "open_data.cosqa"]
    for result in results.values():
        assert (result.status, result.mandatory) == (Status.PASS, False)
        score = result.details["score"]
        assert isinstance(score, float) and score > 0.8


@pytest.mark.usefixtures("samples")
def test_low_score_never_fails(indexed: MakeContext) -> None:
    results = by_id(open_data(indexed("hardcoded_answers")))
    squad = results["open_data.squad"]
    assert squad.status == Status.PASS and not squad.mandatory
    assert squad.details["score"] == 0 and squad.details["misses"]


def test_offline_skips_without_changing_the_verdict(indexed: MakeContext) -> None:
    results = by_id(open_data(indexed()))
    assert {(r.status, r.mandatory) for r in results.values()} == {(Status.SKIPPED, False)}
    assert "downloaded" in (results["open_data.squad"].found or "")


@pytest.mark.usefixtures("samples")
def test_no_open_files_when_the_section_is_not_wanted(indexed: MakeContext) -> None:
    context = indexed()
    context.config.sections = [Section.PLANTED]
    list(planted(context))
    assert not any("Builder" in p.read_text() for p in context.ws.corpus.rglob("*.md"))
