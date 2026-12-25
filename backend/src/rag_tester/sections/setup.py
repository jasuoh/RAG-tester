"""Setup: does the project install, lint and contain what the subject asks for?"""

import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Status
from rag_tester.core.process import ended
from rag_tester.core.readme import (
    TOPICS,
    ai_problem,
    foreign_language,
    recall_problem,
    references_problem,
    topic_problems,
)
from rag_tester.core.source import MODEL_FIELDS, ProjectSource
from rag_tester.core.workspace import ProjectError

FILES = ("src", "pyproject.toml", "uv.lock", "README.md", "Makefile")
RULES = ("install", "run", "debug", "clean", "lint")
MODEL_NAME = "Qwen/Qwen3-0.6B"
LARGE_FILE_BYTES = 5_000_000
INSTALL_TIMEOUT_S = 1200
LINT_TIMEOUT_S = 300
FIRST_LINE = re.compile(
    r"([*_])This project has been created as part of the 42 curriculum by [^*_\s].*\1"
)
RULE = re.compile(r"^([^\s#:=][^#:=]*):(?!=)", re.MULTILINE)
LEXICAL = re.compile(r"bm[\W_]?25|okapi|tf[\W_]?idf|inverse[\W_]document", re.IGNORECASE)


ECHO = re.compile(r"\s*@?(echo|printf)\b[^&;|]*$")
# The options of chapter V.2, and whether --strict includes them.
MYPY_OPTIONS = {
    "--warn-return-any": True,
    "--warn-unused-ignores": True,
    "--ignore-missing-imports": False,
    "--disallow-untyped-defs": True,
    "--check-untyped-defs": True,
}
MYPY_FILES = ("pyproject.toml", "mypy.ini", ".mypy.ini", "setup.cfg")


def make_rules(makefile: str) -> set[str]:
    """Return the names of all rules in a Makefile."""
    return {name for match in RULE.finditer(makefile) for name in match[1].split()}


def lint_problems(commands: str, settings: str) -> list[str]:
    """Return what the lint rule leaves out. mypy may also read its options from a file."""
    run = "\n".join(line for line in commands.splitlines() if not ECHO.match(line))
    missing = [tool for tool in ("flake8", "mypy") if not re.search(rf"\b{tool}\b", run)]
    if "mypy" in missing:
        return missing
    strict = "--strict" in run
    for option, in_strict in MYPY_OPTIONS.items():
        name = option.removeprefix("--").replace("-", "_")
        if not (option in run or name in settings or (strict and in_strict)):
            missing.append(option)
    return missing


def readme_first_line_ok(readme: str) -> bool:
    """Tell whether the first line is the subject's sentence in italics."""
    first = readme.removeprefix("\ufeff").split("\n", 1)[0].strip()
    return FIRST_LINE.fullmatch(first) is not None


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _some(items: Sequence[str], limit: int = 8) -> str:
    rest = len(items) - limit
    return ", ".join(items[:limit]) + (f" and {rest} more" if rest > 0 else "")


def setup(ctx: RunContext) -> Iterator[CheckResult]:
    """Copy the project, read its files, install it and lint it."""
    title = "Project can be copied"
    try:
        ctx.create_workspace()
    except ProjectError as error:
        yield ctx.result("setup.project", title, Status.FAIL, subject_ref="X", found=str(error))
        return
    yield ctx.result(
        "setup.project", title, Status.PASS, details={"commit": ctx.ws.commit}, subject_ref="X"
    )
    yield from _files(ctx)
    yield from _code(ctx)
    yield from _readme(ctx)

    install = ctx.run("uv", "sync", timeout_s=INSTALL_TIMEOUT_S)
    yield ctx.result(
        "setup.install",
        "uv sync installs the project",
        Status.PASS if install.returncode == 0 else Status.FAIL,
        ran=install,
        subject_ref="V.4",
        expected="exit code 0",
        found="It ended without an error" if install.returncode == 0 else ended(install),
    )
    if install.returncode != 0:
        return
    # Linted before the corpus arrives, so vLLM's own style is not held against the project.
    lint = ctx.run("make", "lint", timeout_s=LINT_TIMEOUT_S)
    status, found = Status.PASS, "It ended without an error"
    if lint.returncode != 0:
        status, found = Status.FAIL, ended(lint)
    else:
        commands = ctx.run("make", "-n", "lint", timeout_s=LINT_TIMEOUT_S).output
        settings = "\n".join(_read(ctx.ws.root / name) for name in MYPY_FILES)
        if missing := lint_problems(commands, settings):
            status = Status.WARN
            found = f"It ended without an error, but this is missing: {', '.join(missing)}"
    yield ctx.result(
        "setup.lint",
        "make lint finds no problem",
        status,
        ran=lint,
        subject_ref="V.2",
        expected="No error from flake8 and mypy, with the five mypy options of the subject",
        found=found,
    )
    ctx.ensure_corpus()
    ctx.prepare_data()


def _files(ctx: RunContext) -> Iterator[CheckResult]:
    root = ctx.ws.root

    def judge(
        id: str, title: str, problems: Sequence[str], bad: Status, ref: str, expected: str
    ) -> CheckResult:
        return ctx.result(
            id,
            title,
            bad if problems else Status.PASS,
            subject_ref=ref,
            expected=expected,
            found=_some(problems),
        )

    changes = ctx.ws.uncommitted
    yield judge(
        "setup.uncommitted",
        "Everything is committed",
        changes,
        Status.WARN,
        "X",
        "no changed or new files, because only the last commit is graded",
    )
    missing = [f"{name} is missing" for name in FILES if not (root / name).exists()]
    yield judge("setup.files", "Required files exist", missing, Status.FAIL, "X", ", ".join(FILES))
    rules = make_rules(_read(root / "Makefile"))
    absent = [f"{rule} is missing" for rule in RULES if rule not in rules]
    yield judge(
        "setup.makefile", "Makefile has all rules", absent, Status.FAIL, "V.2", ", ".join(RULES)
    )
    large = [
        f"{path.relative_to(root)} ({path.stat().st_size // 1_000_000} MB)"
        for path in sorted(root.rglob("*"))
        if ".git" not in path.relative_to(root).parts
        and path.is_file()
        and not path.is_symlink()
        and path.stat().st_size > LARGE_FILE_BYTES
    ]
    yield judge(
        "setup.large_files", "No large files", large, Status.WARN, "X", "no data or model weights"
    )


def _code(ctx: RunContext) -> Iterator[CheckResult]:
    source = ProjectSource(ctx.ws.root)
    everything = "\n".join([*source.texts.values(), _read(ctx.ws.root / "pyproject.toml")])

    problems = [f"{name}: {problem}" for name, problem in source.model_problems().items()]
    yield ctx.result(
        "setup.models",
        "All eight pydantic models exist",
        Status.FAIL if problems else Status.PASS,
        subject_ref="VI.4",
        expected=", ".join(MODEL_FIELDS),
        found=_some(problems),
    )
    uses_fire = source.imports("fire")
    yield ctx.result(
        "setup.fire",
        "Command line uses Python Fire",
        Status.PASS if uses_fire else Status.FAIL,
        subject_ref="VI.6",
        expected="fire is imported somewhere under src/",
        found="" if uses_fire else "no import found",
    )
    uses = source.moulinette_uses()
    yield ctx.result(
        "setup.moulinette_use",
        "Moulinette is not used by the project",
        Status.FAIL if uses else Status.PASS,
        subject_ref="VI.6",
        expected="no import or call",
        found=_some(uses),
    )
    lexical = LEXICAL.search(everything)
    yield ctx.result(
        "setup.lexical",
        "BM25 or TF-IDF is used",
        Status.PASS if lexical else Status.WARN,
        subject_ref="VI.1",
        expected="at least one of the two",
        found=f"found {lexical[0]}" if lexical else "no sign of either; be ready to show it",
    )
    progress = source.imports("tqdm")
    yield ctx.result(
        "setup.tqdm",
        "Progress bars use tqdm",
        Status.PASS if progress else Status.WARN,
        subject_ref="V.4",
        expected="tqdm is imported somewhere under src/",
        found="" if progress else "no import found",
    )
    undocumented, total = source.missing_docstrings()
    yield ctx.result(
        "setup.docstrings",
        "Functions and classes have docstrings",
        Status.WARN if undocumented else Status.PASS,
        subject_ref="V.1",
        expected="all of them",
        found=f"{len(undocumented)} of {total} without: {_some(undocumented)}"
        if undocumented
        else "",
    )
    named = MODEL_NAME in everything
    yield ctx.result(
        "setup.model_name",
        f"{MODEL_NAME} is the model",
        Status.PASS if named else Status.WARN,
        subject_ref="V.4",
        expected=f"{MODEL_NAME} appears in the code",
        found="" if named else "not found",
    )


def _readme(ctx: RunContext) -> Iterator[CheckResult]:
    readme = _read(ctx.ws.root / "README.md")
    first_ok = readme_first_line_ok(readme)
    yield ctx.result(
        "setup.readme_first_line",
        "README starts with the 42 sentence",
        Status.PASS if first_ok else Status.FAIL,
        subject_ref="VIII",
        expected="*This project has been created as part of the 42 curriculum by <login>.*",
        found="" if first_ok else readme.split("\n", 1)[0][:200] or "empty",
    )
    topics = topic_problems(readme)
    language = foreign_language(readme)
    checks = {
        "sections": (
            "README covers all topics",
            ". ".join(topics),
            f"A section for each of these: {', '.join(TOPICS)}",
        ),
        "references": (
            "README lists references",
            references_problem(readme),
            "Documentation, articles or tutorials about the topic, in Resources",
        ),
        "ai": (
            "README explains how AI was used",
            ai_problem(readme),
            "For which tasks and which parts of the project, in Resources",
        ),
        "recall": (
            "README gives the recall scores",
            recall_problem(readme),
            "Your recall@k as numbers, in Performance analysis",
        ),
        "english": (
            "README is in English",
            f"It looks {language}" if language else None,
            "The whole README in English",
        ),
    }
    for name, (title, problem, expected) in checks.items():
        yield ctx.result(
            f"setup.readme_{name}",
            title,
            Status.WARN if problem else Status.PASS,
            subject_ref="VIII",
            expected=expected,
            found=problem or "",
        )
