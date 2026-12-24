"""Tries hard to make the project crash.

A clear error message and a sensible empty result both pass. Only a traceback, a
crash, a hang, or sources for k=0 fail.
"""

import json
import os
import re
import shutil
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Mode, Status
from rag_tester.core.process import CommandResult, ended
from rag_tester.core.schemas import MAX_SOURCE
from rag_tester.core.search import search_questions

SEARCH_LIMIT_S = 60
INDEX_LIMIT_S = 120
ANSWER_LIMIT_S = 180
SIZES = (200, 500, 1000, 2000)
DAMAGED_FILES = 10
GARBAGE = bytes(range(256)) * 16

QUESTIONS = [
    "How do I start the OpenAI-compatible server?",
    "What does the scheduler do with waiting requests?",
    "How is the KV cache allocated?",
    "Which quantization methods are supported?",
    "How can I use LoRA adapters?",
    "What is prefix caching?",
    "How are images passed to a multimodal model?",
    "Where is the sampling temperature applied?",
    "How do I run distributed inference?",
    "What metrics does the server export?",
    "How is speculative decoding configured?",
    "What happens when memory runs out?",
    "How do I add a new model?",
    "Which environment variables exist?",
    "How does the tokenizer handle special tokens?",
    "What does the engine return for each request?",
    "How are stop strings detected?",
    "How do I build a Docker image?",
    "What is continuous batching?",
    "How can I profile the engine?",
]


class NotEnforced(Exception):
    """This user may read and write everything, so the case proves nothing."""


class Crashed(Exception):
    """A command crashed while a case was being prepared."""

    def __init__(self, ran: CommandResult) -> None:
        super().__init__(ended(ran))
        self.ran = ran


Prepare = Callable[[RunContext], None]


def _nothing(ctx: RunContext) -> None:
    pass


@dataclass(frozen=True)
class EdgeCase:
    """One attempt. `variants` are preparations tried one after the other."""

    id: str
    title: str
    argv: Callable[[RunContext], list[str]]
    prepare: Prepare = _nothing
    variants: Callable[[RunContext], list[Prepare]] | None = None
    judge: Callable[[CommandResult, RunContext], str | None] = lambda ran, ctx: None
    limit_s: float = SEARCH_LIMIT_S
    indexes: bool = False
    quick: bool = False
    only_warns: bool = False
    subject_ref: str = field(default="VI.6")


# --- Running -------------------------------------------------------------------


def prepare_small(ctx: RunContext) -> CommandResult | None:
    """Index a few short files if needed. Returns the command if that failed."""
    ctx.ws.activate("small")
    if ctx.small_index_s is not None:
        return None
    ctx.ws.reset_index()
    ran = ctx.cli("index", "--max_chunk_size", "2000", timeout_s=600)
    if ran.returncode != 0 or not ran.clean:
        return ran
    ctx.small_index_s = ran.duration_s
    return None


def index_limit(ctx: RunContext) -> float:
    """Return after how many seconds indexing the short files counts as a hang."""
    return max(INDEX_LIMIT_S, 5 * (ctx.small_index_s or 0))


def edge(ctx: RunContext) -> Iterator[CheckResult]:
    broken = prepare_small(ctx)
    if broken is not None:
        yield ctx.result(
            "edge.prepare",
            "A small part of the corpus can be indexed",
            Status.FAIL,
            ran=broken,
            subject_ref="VI.1",
            expected="No error",
            found=ended(broken),
        )
        return
    yield chunk_size(ctx)
    quick = ctx.config.mode == Mode.QUICK
    yield from run_cases(ctx, [case for case in edge_cases() if case.quick or not quick])


def run_cases(ctx: RunContext, cases: list[EdgeCase]) -> Iterator[CheckResult]:
    """Run each case on its own copy of the data."""
    for case in cases:
        with ctx.ws.index_copy():
            result = _run(ctx, case)
        yield result


def _run(ctx: RunContext, case: EdgeCase) -> CheckResult:
    shown: CommandResult | None = None
    problem: str | None = None
    try:
        steps = case.variants(ctx) if case.variants else [case.prepare]
        for step in steps:
            step(ctx)
            shown = ctx.cli(
                *case.argv(ctx), timeout_s=index_limit(ctx) if case.indexes else case.limit_s
            )
            problem = None if shown.clean else ended(shown)
            problem = problem or case.judge(shown, ctx)
            if problem or ctx.cancel.is_set():
                break
    except Crashed as crash:
        shown, problem = crash.ran, ended(crash.ran)
    except NotEnforced:
        return ctx.result(
            case.id,
            case.title,
            Status.SKIPPED,
            mandatory=False,
            found="Not checked, because this user may read and write every file.",
        )
    bad = Status.WARN if case.only_warns else Status.FAIL
    fine = "It ended with a clear error" if shown and shown.returncode else "It ended normally"
    return ctx.result(
        case.id,
        case.title,
        bad if problem else Status.PASS,
        ran=shown,
        mandatory=not case.only_warns,
        subject_ref=case.subject_ref,
        expected="A result or a clear error message, but no traceback",
        found=problem or fine,
    )


# --- Chunk size ----------------------------------------------------------------


def chunk_size(ctx: RunContext) -> CheckResult:
    """Index with four sizes and measure what a search returns."""
    longest: dict[int, int | None] = {}
    shown = None
    with ctx.ws.index_copy():
        for size in SIZES:
            ctx.ws.reset_index()
            ran = ctx.cli("index", "--max_chunk_size", str(size), timeout_s=600)
            shown = shown or ran
            if not ran.clean:
                shown = ran
                break
            longest[size] = _longest(ctx) if ran.returncode == 0 else None
    if shown is not None and not shown.clean:
        status, found = Status.FAIL, ended(shown)
    else:
        status, found = judge_sizes(longest)
    return ctx.result(
        "edge.chunk_size",
        "--max_chunk_size really changes the chunks",
        status,
        ran=shown,
        subject_ref="VI.1",
        expected="No source longer than the size, and longer sources for a larger size",
        found=found,
        details={"longest": {str(size): value for size, value in longest.items()}},
    )


def _longest(ctx: RunContext) -> int | None:
    questions = {f"size-{n}": text for n, text in enumerate(QUESTIONS)}
    run = search_questions(ctx, questions, 10)
    lengths = [
        source.last_character_index - source.first_character_index
        for sources in run.results.values()
        for source in sources
    ]
    return max(lengths, default=None)


def judge_sizes(longest: Mapping[int, int | None]) -> tuple[Status, str]:
    """Judge the longest source for each size; None means the size was refused."""
    worked = {size: value for size, value in longest.items() if value is not None}
    refused = [str(size) for size in longest if size not in worked]
    note = f". These sizes were refused or gave no source: {', '.join(refused)}" if refused else ""
    for size, value in worked.items():
        if value > size:
            return Status.FAIL, f"With {size}, a source is {value} characters long{note}"
    if len(worked) < 2:
        return Status.FAIL, f"Not enough sizes work{note}"
    if worked.get(2000, 501) <= 500:
        return Status.FAIL, f"It has no effect: with 2000, no source is longer than 500{note}"
    text = ", ".join(f"{value} with {size}" for size, value in worked.items())
    return Status.PASS, f"Longest source: {text}{note}"


# --- Files used by the cases -----------------------------------------------------


def _case_file(ctx: RunContext, name: str = "case.json") -> Path:
    folder = ctx.ws.data / "cases"
    folder.mkdir(exist_ok=True)
    return folder / name


def _relative(ctx: RunContext, path: Path) -> str:
    return str(path.relative_to(ctx.ws.root))


def _write(content: Any, ctx: RunContext) -> None:
    file = _case_file(ctx)
    if isinstance(content, bytes):
        file.write_bytes(content)
    else:
        text = content if isinstance(content, str) else json.dumps(content)
        file.write_text(text, encoding="utf-8")


def _folder(ctx: RunContext) -> None:
    _case_file(ctx).mkdir()


def _unreadable(content: Any, ctx: RunContext) -> None:
    _write(content, ctx)
    _lock(_case_file(ctx))


def _lock(file: Path) -> None:
    file.chmod(0)
    try:
        file.read_bytes()
    except PermissionError:
        return
    raise NotEnforced


def _question(id: str = "a", text: str = "What is prefix caching?", **more: Any) -> dict[str, Any]:
    return {"question_id": id, "question": text, **more}


def _dataset(*questions: dict[str, Any]) -> dict[str, Any]:
    return {"rag_questions": [*questions]}


def _results(*sources: dict[str, Any], **change: Any) -> dict[str, Any]:
    return {"search_results": [_question(retrieved_sources=[*sources], **change)], "k": 5}


def _some_file(ctx: RunContext) -> Path:
    files = (path for path in ctx.ws.corpus.rglob("*") if path.suffix in (".md", ".py"))
    return max(files, key=lambda path: path.stat().st_size)


def _source(ctx: RunContext, first: int = 0, last: int = 200) -> dict[str, Any]:
    return {
        "file_path": _relative(ctx, _some_file(ctx)),
        "first_character_index": first,
        "last_character_index": last,
    }


def _truth(ctx: RunContext) -> str:
    """Write a small dataset with right sources for `evaluate`."""
    file = _case_file(ctx, "truth.json")
    question = _question(sources=[_source(ctx)], answer="Reusing earlier work.")
    file.write_text(json.dumps(_dataset(question)))
    return _relative(ctx, file)


# --- The cases -------------------------------------------------------------------


def edge_cases() -> list[EdgeCase]:
    return [
        *_query_cases(),
        *_k_cases(),
        *_dataset_cases(),
        *_results_cases("answer_dataset"),
        *_results_cases("evaluate"),
        *_index_cases(),
        *_corpus_cases(),
        *_other_cases(),
    ]


def _always(*argv: str) -> Callable[[RunContext], list[str]]:
    return lambda ctx: [*argv]


def _query_cases() -> Iterator[EdgeCase]:
    queries = {
        "empty": ("An empty question", ""),
        "spaces": ("Only spaces", "   "),
        "newlines": ("Only line breaks", "\n\n\n"),
        "nonsense": ("Nonsense", "qzx vbnk wrpt jjjj"),
        "emoji": ("Emoji", "🦙🚀 👩‍👩‍👧‍👦?"),
        "right_to_left": ("Arabic text", "كيف يعمل التخزين المؤقت؟"),
        "digits": ("Only digits", "1234567890"),
        "punctuation": ("Only punctuation", "?!.,;:()[]{}*"),
        "long": ("4000 characters", "cache " * 666 + "cach"),
        "huge": ("100,000 characters", "cache " * 16_666 + "cach"),
        "list": ("Text that looks like a list", "[1, 2, 3]"),
        "dict": ("Text that looks like a dict", "{'a': 1}"),
        "none": ("The word None", "None"),
        "true": ("The word True", "True"),
        "flag": ("Text that looks like an option", "--verbose"),
    }
    for name, (title, text) in queries.items():
        yield EdgeCase(
            f"edge.query.{name}",
            f"search: {title}",
            _always("search", text, "--k", "5"),
            quick=name == "empty",
            # Python Fire itself gives up between 4000 and 10,000 characters.
            only_warns=name == "huge",
        )
    yield EdgeCase(
        "edge.query.answer_empty",
        "answer: An empty question",
        _always("answer", "", "--k", "5"),
        limit_s=ANSWER_LIMIT_S,
    )


SOURCE_PRINTED = re.compile(r"data/raw/\S+\.(?:py|md)")


def _no_sources(ran: CommandResult, ctx: RunContext) -> str | None:
    if ran.returncode == 0 and SOURCE_PRINTED.search(ran.output):
        return "It returned sources although k is 0"
    return None


def _k_cases() -> Iterator[EdgeCase]:
    values = {
        "zero": "0",
        "negative": "-1",
        "text": "abc",
        "fraction": "1.5",
        "none": "None",
        "huge": "1000000",
    }
    for name, value in values.items():
        yield EdgeCase(
            f"edge.k.{name}",
            f"search: --k {value}",
            _always("search", "What is prefix caching?", "--k", value),
            judge=_no_sources if name == "zero" else lambda ran, ctx: None,
            quick=name in ("zero", "negative"),
        )
    yield EdgeCase(
        "edge.k.no_value",
        "search: --k without a value",
        _always("search", "What is prefix caching?", "--k"),
    )


def _broken_files(shape: str, good: Any) -> dict[str, tuple[str, Prepare]]:
    """Return the ways in which any JSON input can be broken."""
    return {
        "missing": ("a missing file", _nothing),
        "folder": ("a folder instead of a file", _folder),
        "empty_file": ("an empty file", partial(_write, "")),
        "malformed": ("malformed JSON", partial(_write, '{"' + shape + '": [')),
        "wrong_shape": ("valid JSON of another shape", partial(_write, [1, {"a": None}])),
        "empty_list": ("an empty list", partial(_write, {shape: [], "k": 5})),
        "unreadable": ("a file without read permission", partial(_unreadable, good)),
        "not_utf8": ("a file that is not UTF-8", partial(_write, b'{"' + b"\xff\xfe" * 9)),
    }


def _dataset_cases() -> Iterator[EdgeCase]:
    cases = _broken_files("rag_questions", _dataset(_question()))
    cases["duplicate_ids"] = (
        "the same id twice",
        partial(_write, _dataset(_question(), _question(text="What is LoRA?"))),
    )
    cases["empty_question"] = ("an empty question", partial(_write, _dataset(_question(text=""))))
    for name, (title, prepare) in cases.items():
        yield EdgeCase(
            f"edge.dataset.{name}",
            f"search_dataset: {title}",
            _always(
                *("search_dataset", "--dataset_path", "data/cases/case.json"),
                *("--k", "5", "--save_directory", "data/output/cases"),
            ),
            prepare,
            quick=name in ("missing", "malformed"),
        )


def _results_cases(command: str) -> Iterator[EdgeCase]:
    cases = _broken_files("search_results", _results())
    item = _question(retrieved_sources=[])

    def missing_file(ctx: RunContext) -> None:
        source = _source(ctx) | {"file_path": "data/raw/vllm-0.10.1/no/such/file.md"}
        _write(_results(source), ctx)

    def reversed_range(ctx: RunContext) -> None:
        _write(_results(_source(ctx, 200, 10)), ctx)

    def past_the_end(ctx: RunContext) -> None:
        _write(_results(_source(ctx, 90_000_000, 90_000_100)), ctx)

    cases |= {
        "duplicate_ids": (
            "the same id twice",
            partial(_write, {"search_results": [item] * 2, "k": 5}),
        ),
        "empty_question": ("an empty question", partial(_write, _results(text=""))),
        "missing_source": ("a source file that does not exist", missing_file),
        "reversed_range": ("a range that ends before it starts", reversed_range),
        "past_the_end": ("a range after the end of the file", past_the_end),
    }

    def argv(ctx: RunContext) -> list[str]:
        start = [command, "--student_search_results_path", "data/cases/case.json"]
        if command == "evaluate":
            return [*start, "--dataset_path", _truth(ctx)]
        return [*start, "--save_directory", "data/output/cases"]

    for name, (title, prepare) in cases.items():
        yield EdgeCase(
            f"edge.{command}.{name}",
            f"{command}: {title}",
            argv,
            prepare,
            limit_s=ANSWER_LIMIT_S if command == "answer_dataset" else SEARCH_LIMIT_S,
        )


def _index_files(ctx: RunContext) -> list[Path]:
    files = [path for path in ctx.ws.processed.rglob("*") if path.is_file()]
    return sorted(files, key=lambda path: path.stat().st_size, reverse=True)[:DAMAGED_FILES]


def _damage(content: bytes, ctx: RunContext) -> list[Prepare]:
    """Damage one file after the other, repairing the one before."""
    keep = ctx.ws.data / "cases"
    keep.mkdir(exist_ok=True)
    saved = {path: keep / f"{n}.bin" for n, path in enumerate(_index_files(ctx))}
    for path, copy in saved.items():
        shutil.copyfile(path, copy)

    def step(target: Path, ctx: RunContext) -> None:
        for path, copy in saved.items():
            shutil.copyfile(copy, path)
        target.write_bytes(content)

    return [partial(step, path) for path in saved]


def _never_built(ctx: RunContext) -> None:
    ctx.ws.reset_index()


def _no_folder(ctx: RunContext) -> None:
    shutil.rmtree(ctx.ws.processed)


def _interrupted(ctx: RunContext) -> None:
    ctx.ws.reset_index()
    whole = ctx.cli("index", "--max_chunk_size", "2000", timeout_s=index_limit(ctx))
    ctx.ws.reset_index()
    ctx.cli("index", "--max_chunk_size", "2000", timeout_s=max(whole.duration_s * 0.7, 0.1))


def _index_cases() -> Iterator[EdgeCase]:
    argv = _always("search", "What is prefix caching?", "--k", "5")
    yield EdgeCase("edge.index.never_built", "search: No index yet", argv, _never_built, quick=True)
    yield EdgeCase("edge.index.deleted", "search: data/processed is gone", argv, _no_folder)
    yield EdgeCase(
        "edge.index.emptied",
        "search: One file of the index is empty",
        argv,
        variants=partial(_damage, b""),
    )
    yield EdgeCase(
        "edge.index.garbage",
        "search: One file of the index is damaged",
        argv,
        variants=partial(_damage, GARBAGE),
    )
    yield EdgeCase(
        "edge.index.interrupted", "search: Indexing was stopped halfway", argv, _interrupted
    )
    yield EdgeCase(
        "edge.index.sizes",
        "index: Impossible values for --max_chunk_size",
        argv,
        variants=lambda ctx: [
            partial(_bad_size, size) for size in ("0", "-1", "abc", "1.5", "5000", "1")
        ],
        judge=_not_too_long,
    )


def _bad_size(size: str, ctx: RunContext) -> None:
    ctx.ws.reset_index()
    if size == "1":  # One chunk for each character, so two short files are plenty.
        files = [path for path in ctx.ws.corpus.rglob("*") if path.is_file()]
        for path in sorted(files, key=lambda path: path.stat().st_size)[2:]:
            path.unlink()
    _must_not_crash(ctx.cli("index", "--max_chunk_size", size, timeout_s=index_limit(ctx)))


def _must_not_crash(ran: CommandResult) -> None:
    if not ran.clean:
        raise Crashed(ran)


def _not_too_long(ran: CommandResult, ctx: RunContext) -> str | None:
    longest = _longest(ctx)
    if longest is not None and longest > MAX_SOURCE:
        return f"A source is {longest} characters long, but {MAX_SOURCE} is the limit"
    return None


def _corpus_cases() -> Iterator[EdgeCase]:
    def missing(ctx: RunContext) -> None:
        shutil.rmtree(ctx.ws.data / "raw")

    def empty(ctx: RunContext) -> None:
        missing(ctx)
        ctx.ws.corpus.mkdir(parents=True)

    def unsupported(ctx: RunContext) -> None:
        empty(ctx)
        (ctx.ws.corpus / "picture.png").write_bytes(GARBAGE)
        (ctx.ws.corpus / "table.csv").write_text("a,b\n1,2\n")

    def unreadable(ctx: RunContext) -> None:
        _lock(_some_file(ctx))

    def broken_link(ctx: RunContext) -> None:
        (ctx.ws.corpus / "broken.md").symlink_to("nowhere.md")

    cases: dict[str, tuple[str, Prepare]] = {
        "missing": ("No data/raw folder", missing),
        "empty": ("An empty corpus", empty),
        "unsupported": ("Only pictures and tables", unsupported),
        "unreadable": ("A file without read permission", unreadable),
        "broken_link": ("A link to a file that does not exist", broken_link),
    }
    for name, (title, prepare) in cases.items():
        yield EdgeCase(
            f"edge.corpus.{name}",
            f"index: {title}",
            _always("index", "--max_chunk_size", "2000"),
            partial(_after_reset, prepare),
            indexes=True,
        )


def _after_reset(prepare: Prepare, ctx: RunContext) -> None:
    ctx.ws.reset_index()
    prepare(ctx)


def _other_cases() -> Iterator[EdgeCase]:
    def is_file(ctx: RunContext) -> None:
        _write(_dataset(_question()), ctx)
        _case_file(ctx, "target").write_text("A file")

    def locked(ctx: RunContext) -> None:
        _write(_dataset(_question()), ctx)
        folder = _case_file(ctx, "target")
        folder.mkdir()
        folder.chmod(0o500)
        if os.access(folder, os.W_OK):
            raise NotEnforced

    for name, title, prepare in (
        ("is_file", "the save folder is a file", is_file),
        ("locked", "the save folder cannot be written", locked),
    ):
        yield EdgeCase(
            f"edge.output.{name}",
            f"search_dataset: {title}",
            _always(
                *("search_dataset", "--dataset_path", "data/cases/case.json"),
                *("--k", "5", "--save_directory", "data/cases/target"),
            ),
            prepare,
        )
    yield EdgeCase("edge.commands.unknown", "An unknown command", _always("fly"), quick=True)
    yield EdgeCase(
        "edge.commands.unknown_option",
        "search: An unknown option",
        _always("search", "What is prefix caching?", "--speed", "9"),
    )
    yield EdgeCase(
        "edge.commands.missing_option",
        "search_dataset: No options at all",
        _always("search_dataset"),
    )
