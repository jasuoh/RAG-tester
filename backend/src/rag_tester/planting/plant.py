"""Puts made-up facts into the corpus and lets the project index them."""

from pathlib import Path

from rag_tester.core.context import Planted, RunContext
from rag_tester.core.models import Mode, Section
from rag_tester.core.seeds import rng_for
from rag_tester.planting.facts import Folders, Planting, allowed_folders, make_facts
from rag_tester.planting.open_data import OpenData, load_open_data

INDEX_TIMEOUT_S = 600
SLOW_INDEX_S = 300


def _corpus(ctx: RunContext) -> Path:
    if ctx.data.corpus is None:
        raise RuntimeError("facts need a corpus")
    return ctx.data.corpus


def _folders(ctx: RunContext) -> Folders:
    answered = [path for path in (ctx.data.docs_answered, ctx.data.code_answered) if path]
    return allowed_folders(_corpus(ctx), answered)


def _planting(ctx: RunContext) -> Planting:
    return make_facts(_corpus(ctx), _folders(ctx), rng_for(ctx.config.seed, "facts"))


def _write(ctx: RunContext, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = ctx.ws.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def plant(ctx: RunContext) -> Planted:
    """Add the facts to an indexed corpus and index again without cleaning.

    Quick rehearsals and slow projects use the small slice instead of the whole corpus.
    """
    if ctx.planted is not None:
        ctx.ws.activate(ctx.planted.where)
        return ctx.planted
    slow = ctx.first_index_s is not None and ctx.first_index_s > SLOW_INDEX_S
    where = "slice" if ctx.config.mode == Mode.QUICK or slow else "full"
    return _plant_in(ctx, _planting(ctx), _open_data(ctx), where)


def plant_again_in_slice(ctx: RunContext, world: Planted) -> Planted:
    """Index the same new files in the slice, starting from nothing."""
    return _plant_in(ctx, world.planting, world.open_data, "slice")


def _open_data(ctx: RunContext) -> OpenData:
    """Return the open questions, which are indexed together with the facts to save time."""
    if ctx.config.mode == Mode.QUICK or Section.OPEN_DATA not in ctx.config.sections:
        return OpenData()
    return load_open_data(ctx.config.cache_dir, _folders(ctx), rng_for(ctx.config.seed, "open"))


def _plant_in(ctx: RunContext, planting: Planting, open_data: OpenData, where: str) -> Planted:
    ctx.ws.activate(where)
    if where == "slice":
        ctx.ws.reset_index()
    _write(ctx, planting.files | open_data.files)
    ran = ctx.cli("index", "--max_chunk_size", "2000", timeout_s=INDEX_TIMEOUT_S)
    ctx.planted = Planted(planting=planting, open_data=open_data, where=where, ran=ran)
    return ctx.planted
