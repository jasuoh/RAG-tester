"""Indexes the whole corpus and takes the time."""

import os
from collections.abc import Iterator
from pathlib import Path

from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import CommandResult, ended
from rag_tester.core.recall import time_status

WARN_AFTER_S = 300
FAIL_AFTER_S = 600
DOWNLOAD_BYTES = 10_000_000


def pc_load() -> float:
    """Return the average load per processor."""
    return round(os.getloadavg()[0] / (os.cpu_count() or 1), 2)


def _size(folder: Path) -> int:
    return sum(
        file.stat().st_size
        for file in folder.rglob("*")
        if file.is_file() and not file.is_symlink()
    )


def index_corpus(ctx: RunContext, timed: bool = True) -> CommandResult:
    """Index the active corpus from a clean state."""
    ctx.ws.reset_index()
    return ctx.cli("index", "--max_chunk_size", "2000", timeout_s=FAIL_AFTER_S, timed=timed)


def index(ctx: RunContext) -> Iterator[CheckResult]:
    title = "The whole corpus is indexed"
    if ctx.data.corpus is None:
        yield ctx.result(
            "index.run", title, Status.SKIPPED, found="The vLLM 0.10.1 corpus was not found."
        )
        return
    ctx.ws.activate("full")
    models = ctx.config.cache_dir / "huggingface"
    before = _size(models)
    ran = index_corpus(ctx)
    problem = None
    if ran.timed_out:
        problem = "It was stopped after 10 minutes"
    elif ran.returncode != 0 or not ran.clean:
        problem = ended(ran)
    elif not any(file.is_file() for file in ctx.ws.processed.rglob("*")):
        problem = "Nothing was saved in data/processed"
    yield ctx.result(
        "index.run",
        title,
        Status.FAIL if problem else Status.PASS,
        ran=ran,
        subject_ref="VI.1",
        expected="No error, and an index in data/processed",
        found=problem or "The index was saved",
    )
    if problem:
        return

    note = ""
    ctx.first_index_s = ran.duration_s
    if ran.duration_s > WARN_AFTER_S and _size(models) - before > DOWNLOAD_BYTES:
        again = index_corpus(ctx)
        if again.returncode == 0 and again.clean:
            ran, note = again, " without the download of a model"
            ctx.first_index_s = ran.duration_s
    load = pc_load()
    yield ctx.result(
        "index.time",
        "Indexing is fast enough",
        time_status(ran.duration_s, WARN_AFTER_S, FAIL_AFTER_S),
        subject_ref="VII.1.2",
        expected="At most 5 minutes. We fail it after 10, since the time depends on the PC",
        found=f"{ran.duration_s:.0f} seconds{note}",
        duration_s=ran.duration_s,
        details={"seconds": round(ran.duration_s, 1), "load": load},
    )
