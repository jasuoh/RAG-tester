"""Puts made-up facts into the corpus and lets the project index them."""

from rag_tester.core.context import Planted, RunContext
from rag_tester.core.models import Mode
from rag_tester.core.seeds import rng_for
from rag_tester.planting.facts import Planting, allowed_folders, make_facts

INDEX_TIMEOUT_S = 600
SLOW_INDEX_S = 300


def _planting(ctx: RunContext) -> Planting:
    corpus = ctx.data.corpus
    if corpus is None:
        raise RuntimeError("facts need a corpus")
    answered = [path for path in (ctx.data.docs_answered, ctx.data.code_answered) if path]
    return make_facts(corpus, allowed_folders(corpus, answered), rng_for(ctx.config.seed, "facts"))


def _write(ctx: RunContext, planting: Planting) -> None:
    for name, text in planting.files.items():
        path = ctx.ws.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def plant(ctx: RunContext) -> Planted:
    """Add the facts to an indexed corpus and index again without cleaning.

    Quick rehearsals and slow projects use the small slice instead of the whole corpus.
    """
    if ctx.planted is not None:
        return ctx.planted
    slow = ctx.first_index_s is not None and ctx.first_index_s > SLOW_INDEX_S
    where = "slice" if ctx.config.mode == Mode.QUICK or slow else "full"
    return _plant_in(ctx, _planting(ctx), where)


def plant_again_in_slice(ctx: RunContext, planting: Planting) -> Planted:
    """Index the same facts in the slice, starting from nothing."""
    return _plant_in(ctx, planting, "slice")


def _plant_in(ctx: RunContext, planting: Planting, where: str) -> Planted:
    ctx.ws.activate(where)
    if where == "slice":
        ctx.ws.reset_index()
    _write(ctx, planting)
    ran = ctx.cli("index", "--max_chunk_size", "2000", timeout_s=INDEX_TIMEOUT_S)
    ctx.planted = Planted(planting=planting, where=where, ran=ran)
    return ctx.planted
