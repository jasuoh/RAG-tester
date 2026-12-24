"""Lets the project index the whole corpus."""

from rag_tester.core.context import RunContext
from rag_tester.core.process import CommandResult, ended

INDEX_LIMIT_S = 600


def index_corpus(ctx: RunContext, timed: bool = True) -> CommandResult:
    """Index the whole corpus from a clean state."""
    ctx.ws.activate("full")
    ctx.ws.reset_index()
    ctx.full_indexes += 1
    return ctx.cli("index", "--max_chunk_size", "2000", timeout_s=INDEX_LIMIT_S, timed=timed)


def ensure_indexed(ctx: RunContext) -> None:
    """Index the whole corpus again if a continued rehearsal starts without an index."""
    ctx.ws.activate("full")
    if any(file.is_file() for file in ctx.ws.processed.rglob("*")):
        return
    ran = index_corpus(ctx, timed=False)
    if ran.returncode != 0 or not ran.clean:
        raise RuntimeError(f"index worked before, but not this time: {ended(ran)}\n{ran.output}")
