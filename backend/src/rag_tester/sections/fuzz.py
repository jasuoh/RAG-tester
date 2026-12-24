"""Throws random hostile input at the project for two minutes."""

import base64
import copy
import json
import random
import re
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, JsonValue

from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import CommandResult, ended
from rag_tester.core.seeds import rng_for
from rag_tester.sections.edge import ANSWER_LIMIT_S, SEARCH_LIMIT_S, index_limit, prepare_small

BUDGET_S = 120
BATCH = 10
SHOWN_FINDINGS = 10
FOLDER = "docs"
DATASET = "data/cases/fuzz.json"

Kind = Literal["argument", "dataset", "corpus"]
TITLES: dict[Kind, str] = {
    "argument": "Random values on the command line",
    "dataset": "Random damage in dataset files",
    "corpus": "Random files in the corpus",
}


class FuzzInput(BaseModel):
    """One input, complete enough to repeat it."""

    kind: Kind
    argv: list[str]
    name: str = ""
    content_base64: str = ""

    @property
    def content(self) -> bytes:
        return base64.b64decode(self.content_base64)


# --- Making input ----------------------------------------------------------------

ALPHABETS = (
    "abcdefghijklmnopqrstuvwxyz ",
    "0123456789.-+eE",
    "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~",
    "äöüßéñøłžçµ€½",
    "🦙🚀🔥👩‍💻🏳️‍🌈",
    "漢字かなカナ한국어",
    "\u200b\u202e\u0301\t\r\n\x07\x1b",
)
NUMBERS = (
    "-0",
    "1e9",
    "1e999",
    "nan",
    "inf",
    "0x10",
    "٣",
    "9" * 40,
    "-1",
    "0.1",
    "5,5",
    "[5]",
    "{}",
)
PATHS = (
    *("/", ".", "..", "/dev/null", "/proc/self/mem", "~", "", " ", "a" * 300, "data/raw"),
    *("no/such/file.json", "data/cases/fuzz.json/x", "http://localhost/x.json", "con\nfig.json"),
)
VALUES: tuple[Any, ...] = (
    *(None, True, 0, -1, 1.5, 10**30, "", " ", "text", [], {}, [None], {"a": 1}, "\ud83d"),
)


def _text(rng: random.Random) -> str:
    alphabet = "".join(rng.sample(ALPHABETS, rng.choice((1, 1, 2, 4))))
    size = rng.choice((1, 3, 20, 200, 2000, 20_000))
    return "".join(rng.choices(alphabet, k=size))


def _argument(rng: random.Random) -> FuzzInput:
    question = "What is prefix caching?"
    choices: tuple[Callable[[], list[str]], ...] = (
        lambda: ["search", _text(rng), "--k", "5"],
        lambda: ["search", _text(rng)],
        lambda: ["search", question, "--k", rng.choice(NUMBERS)],
        lambda: ["search", question, "--k", _text(rng)[:100]],
        lambda: [
            *("search_dataset", "--dataset_path", rng.choice(PATHS)),
            *("--k", "5", "--save_directory", "data/output/fuzz"),
        ],
        lambda: [
            *("evaluate", "--student_search_results_path", rng.choice(PATHS)),
            *("--dataset_path", rng.choice(PATHS)),
        ],
        lambda: [
            *("answer_dataset", "--student_search_results_path", rng.choice(PATHS)),
            *("--save_directory", "data/output/fuzz"),
        ],
        lambda: [_text(rng)[:100]],
    )
    return FuzzInput(kind="argument", argv=rng.choice(choices)())


def _question(n: int) -> dict[str, Any]:
    source = {
        "file_path": "data/raw/vllm-0.10.1/README.md",
        "first_character_index": 0,
        "last_character_index": 100,
    }
    return {
        "question_id": f"fuzz-{n}",
        "question": "What is prefix caching?",
        "answer": "Reusing earlier work.",
        "sources": [source],
        "difficulty": "easy",
        "is_valid": True,
    }


def _damaged(rng: random.Random, value: Any) -> Any:
    """Change one random place inside a JSON value."""
    if not isinstance(value, dict | list) or not value or rng.random() < 0.15:
        return copy.deepcopy(rng.choice(VALUES))
    keys = list(value) if isinstance(value, dict) else range(len(value))
    key = rng.choice(keys)
    change = rng.random()
    if change < 0.25:
        del value[key]
    elif change < 0.4 and isinstance(value, list):
        value.append(copy.deepcopy(value[key]))
    else:
        value[key] = _damaged(rng, value[key])
    return value


def _dataset(rng: random.Random) -> FuzzInput:
    data: Any = {"rag_questions": [_question(n) for n in range(3)]}
    for _ in range(rng.choice((1, 1, 2, 5))):
        data = _damaged(rng, data)
    content = json.dumps(data).encode()
    if rng.random() < 0.2:
        content = content[: rng.randrange(len(content) + 1)]
    argv = ["search_dataset", "--dataset_path", DATASET]
    argv += ["--k", "5", "--save_directory", "data/output/fuzz"]
    return FuzzInput(kind="dataset", argv=argv, content_base64=base64.b64encode(content).decode())


NAMES = (
    "a b",
    "-rf",
    "ünï",
    "🦙",
    "quote'\"",
    "line\nbreak",
    "n" * 200,
    ".hidden",
    "50%",
    "[x]",
    "a.b",
)


def _corpus(rng: random.Random) -> FuzzInput:
    text = _text(rng).encode()
    contents: tuple[Callable[[], bytes], ...] = (
        lambda: b"",
        lambda: b"\n" * 5000,
        lambda: rng.randbytes(5000),
        lambda: text + b"\xff\xfe\x80" + text,
        lambda: b"def broken(:\n    return ((\n" + text,
        lambda: b"(" * 5000,
        lambda: b"x = 1; " * 50_000,
        lambda: b"# Title\r\n\r\nText with Windows line endings.\r\n" * 200,
        lambda: b"\xef\xbb\xbf# Starts with a byte order mark\n",
        lambda: b"x = 1\0\0\0\n",
        lambda: b"```python\n" + text,
        lambda: text,
    )
    name = f"{rng.choice(NAMES)}{rng.randrange(10**6)}{rng.choice(('.py', '.md'))}"
    return FuzzInput(
        kind="corpus",
        argv=["index", "--max_chunk_size", "2000"],
        name=name,
        content_base64=base64.b64encode(rng.choice(contents)()).decode(),
    )


def fuzz_inputs(rng: random.Random) -> Iterator[FuzzInput]:
    """Endless input: an argument, a dataset and ten corpus files in turn."""
    while True:
        yield _argument(rng)
        yield _dataset(rng)
        for _ in range(BATCH):
            yield _corpus(rng)


# --- Using it ----------------------------------------------------------------------


def input_limit(argv: Sequence[str]) -> float:
    """Return the same limit as for edge cases, since loading models takes time."""
    return ANSWER_LIMIT_S if argv[0].startswith("answer") else SEARCH_LIMIT_S


def run_inputs(ctx: RunContext, inputs: list[FuzzInput]) -> CommandResult:
    """Run one command with these inputs. Several are possible for corpus files."""
    with ctx.ws.index_copy():
        for item in inputs:
            if item.kind == "dataset":
                _write(ctx.ws.root / DATASET, item.content)
            elif item.kind == "corpus":
                _write(ctx.ws.corpus / FOLDER / item.name, item.content)
        limit = index_limit(ctx) if inputs[0].kind == "corpus" else input_limit(inputs[0].argv)
        return ctx.cli(*inputs[0].argv, timeout_s=limit)


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def failures(ctx: RunContext, inputs: list[FuzzInput]) -> list[tuple[FuzzInput, CommandResult]]:
    """Return the inputs that crash the project, one by one if there are several."""
    ran = run_inputs(ctx, inputs)
    if ran.clean:
        return []
    if len(inputs) == 1:
        return [(inputs[0], ran)]
    found = []
    for item in inputs:
        if ctx.cancel.is_set():
            break
        found += failures(ctx, [item])
    # Together they crash, but none does alone: keep the first with that output.
    return found or [(inputs[0], ran)]


LOCATION = re.compile(r'File "([^"]+)", line (\d+)')
LIBRARY = re.compile(r"site-packages|/lib/python|^<frozen")
ERROR = re.compile(r"^([A-Za-z_][\w.]*)(?::|$)", re.M)


def finding_key(ran: CommandResult) -> str:
    """Name a failure so that equal ones can be grouped."""
    if not ran.traceback:
        return ended(ran)
    places = LOCATION.findall(ran.output)
    after = ran.output[ran.output.rfind(places[-1][0]) :] if places else ran.output
    errors = ERROR.findall(after)
    error = errors[0].rsplit(".", 1)[-1] if errors else "Traceback"
    own = [place for place in places if not LIBRARY.search(place[0])] or places
    return f"{error} in {Path(own[-1][0]).name}, line {own[-1][1]}" if own else error


def fuzz(ctx: RunContext, clock: Callable[[], float] = time.monotonic) -> Iterator[CheckResult]:
    broken = prepare_small(ctx)
    if broken is not None:
        yield ctx.result(
            "fuzz.prepare",
            "A small part of the corpus can be indexed",
            Status.FAIL,
            ran=broken,
            subject_ref="VI.1",
            expected="No error",
            found=ended(broken),
        )
        return
    tried = dict.fromkeys(TITLES, 0)
    findings: dict[Kind, dict[str, dict[str, Any]]] = {kind: {} for kind in TITLES}
    stream = fuzz_inputs(rng_for(ctx.config.seed, "fuzz"))
    end = clock() + BUDGET_S
    while clock() < end and not ctx.cancel.is_set():
        item = next(stream)
        inputs = [item]
        if item.kind == "corpus":
            inputs += [next(stream) for _ in range(BATCH - 1)]
        tried[item.kind] += len(inputs)
        for bad, ran in failures(ctx, inputs):
            finding = findings[bad.kind].setdefault(
                finding_key(ran), {"input": bad, "ran": ran, "times": 0}
            )
            finding["times"] += 1
    for kind, title in TITLES.items():
        yield _judge(ctx, kind, title, tried[kind], findings[kind])


def _judge(
    ctx: RunContext, kind: Kind, title: str, tried: int, findings: dict[str, dict[str, Any]]
) -> CheckResult:
    shown: list[JsonValue] = [
        {
            "problem": key,
            "times": finding["times"],
            "input": finding["input"].model_dump(),
            "command": finding["ran"].argv,
            "output": finding["ran"].output[-3000:],
        }
        for key, finding in list(findings.items())[:SHOWN_FINDINGS]
    ]
    amount = f"{tried} random input{'' if tried == 1 else 's'}"
    status = Status.FAIL if findings else Status.PASS if tried else Status.SKIPPED
    problems = "1 problem" if len(findings) == 1 else f"{len(findings)} different problems"
    return ctx.result(
        f"fuzz.{kind}",
        title,
        status,
        subject_ref="VI.6",
        expected="A result or a clear error message, but no traceback",
        found=f"{problems} in {amount}" if findings else f"No crash in {amount}",
        details={"findings": shown},
    )
