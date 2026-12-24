from pathlib import Path

import pytest

from conftest import MakeContext, by_id
from rag_tester.core.context import RunContext
from rag_tester.core.models import Status
from rag_tester.core.process import CommandResult
from rag_tester.sections.index import index


def test_correct_project(installed: MakeContext) -> None:
    results = by_id(index(installed()))
    assert {id: r.status for id, r in results.items()} == {
        "index.run": Status.PASS,
        "index.time": Status.PASS,
    }
    assert "load" in results["index.time"].details


def test_nothing_in_processed_fails(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = installed()
    fake_index(monkeypatch, context, [1], write=False)
    results = by_id(index(context))
    assert results["index.run"].status == Status.FAIL
    assert "data/processed" in results["index.run"].found
    assert "index.time" not in results


def test_missing_corpus_skips(make_context: MakeContext) -> None:
    context = make_context()
    context.data.corpus = None
    assert by_id(index(context))["index.run"].status == Status.SKIPPED


def fake_index(
    monkeypatch: pytest.MonkeyPatch,
    context: RunContext,
    seconds: list[float],
    downloads: Path | None = None,
    write: bool = True,
) -> list[float]:
    left = list(seconds)

    def cli(*args: str, **options: object) -> CommandResult:
        assert list(context.ws.processed.iterdir()) == [], "must start clean"
        if write:
            (context.ws.processed / "index.json").write_text("{}")
        if downloads is not None and len(left) == len(seconds):
            downloads.mkdir(parents=True)
            (downloads / "model.bin").write_bytes(b"0" * 11_000_000)
        return CommandResult(argv=list(args), returncode=0, output="", duration_s=left.pop(0))

    monkeypatch.setattr(context, "cli", cli)
    return left


@pytest.mark.parametrize(
    ("seconds", "status"), [(299, Status.PASS), (301, Status.WARN), (601, Status.FAIL)]
)
def test_time(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch, seconds: float, status: Status
) -> None:
    context = installed()
    fake_index(monkeypatch, context, [seconds])
    assert by_id(index(context))["index.time"].status == status


def test_slow_first_index_with_download_is_timed_again(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    context = installed()
    context.config.cache_dir = tmp_path / "cache"
    left = fake_index(monkeypatch, context, [400, 100], tmp_path / "cache/huggingface/hub")
    result = by_id(index(context))["index.time"]
    assert left == [] and result.status == Status.PASS
    assert "without the download" in result.found


def test_slow_index_without_download_is_not_repeated(
    installed: MakeContext, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    context = installed()
    context.config.cache_dir = tmp_path / "cache"
    left = fake_index(monkeypatch, context, [400, 100])
    assert by_id(index(context))["index.time"].status == Status.WARN
    assert left == [100]


def test_stopped_index_says_so(installed: MakeContext, monkeypatch: pytest.MonkeyPatch) -> None:
    context = installed()

    def cli(*args: str, **options: object) -> CommandResult:
        return CommandResult(
            argv=list(args), returncode=None, output="", duration_s=600, timed_out=True
        )

    monkeypatch.setattr(context, "cli", cli)
    result = by_id(index(context))["index.run"]
    assert result.status == Status.FAIL and "10 minutes" in result.found
