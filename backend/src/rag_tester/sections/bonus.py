"""Checks the five bonuses with the commands the student entered.

Nothing here changes the verdict, since 42 grades bonuses only after a perfect
mandatory part.
"""

import shlex
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from statistics import median

from rag_tester.core.bonus import BonusConfig, Form, Tried
from rag_tester.core.context import RunContext
from rag_tester.core.models import CheckResult, Event, Status
from rag_tester.core.process import CommandResult, ended, student_env
from rag_tester.core.search import SearchRun, search_questions
from rag_tester.core.seeds import rng_for
from rag_tester.core.server import Reply, ServerError, StudentServer, free_port
from rag_tester.planting.facts import Fact, Folders, Planting, allowed_folders, is_hit, make_facts
from rag_tester.planting.semantic_pairs import semantic_facts

K = 10
BARS = {"docs": 0.80, "code": 0.50}
MEANING_BAR = 0.5
SPEED_COUNTS_AFTER_S = 10
CACHE_GAIN = 0.10
READY_LIMIT_S: float = 60
SEARCH_LIMIT_S = 60
ANSWER_LIMIT_S = 180
INDEX_LIMIT_S = 600

UNCLEAR = "The search finds too few made-up facts to judge this, so show it yourself"
TRIED_QUESTION = "How do I start the server?"
TITLES = {
    "semantic": "Semantic search finds the same meaning in other words",
    "hybrid": "Hybrid search is good at exact words and at meaning",
    "incremental": "Indexing again only does what changed",
    "caching": "Repeated questions are answered from a cache",
    "http": "The HTTP API works and survives bad requests",
}


class ArgumentError(Exception):
    """The student's command cannot be split into arguments."""


def _split(text: str) -> list[str]:
    """Split like a shell, but never run one."""
    try:
        return shlex.split(text)
    except ValueError as error:
        raise ArgumentError(f"{text}: {error}. Check the quotation marks") from error


def _wanted(config: BonusConfig) -> dict[str, bool]:
    return {
        "semantic": bool(config.semantic.search_args.strip()),
        "hybrid": bool(config.hybrid.search_args.strip()),
        "incremental": config.incremental.enabled,
        "caching": config.caching.enabled,
        "http": bool(config.http.command.strip()),
    }


class _Bonus:
    """The small corpus with facts for all bonuses, indexed the student's way."""

    def __init__(self, ctx: RunContext) -> None:
        self.ctx = ctx
        self.config = ctx.config.bonus
        self.exact = make_facts(self._corpus, self.folders, rng_for(ctx.config.seed, "bonus"))
        self.meaning = semantic_facts(self.folders, rng_for(ctx.config.seed, "meaning"))
        self.indexed: CommandResult | None = None
        self._default: SearchRun | None = None

    @property
    def _corpus(self) -> Path:
        if self.ctx.data.corpus is None:
            raise RuntimeError("bonuses need a corpus")
        return self.ctx.data.corpus

    @property
    def folders(self) -> Folders:
        data = self.ctx.data
        answered = [path for path in (data.docs_answered, data.code_answered) if path]
        return allowed_folders(self._corpus, answered)

    def other_facts(self) -> Planting:
        return make_facts(self._corpus, self.folders, rng_for(self.ctx.config.seed, "bonus-2"))

    def write(self, files: dict[str, str]) -> None:
        for name, text in files.items():
            path = self.ctx.ws.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def index(self) -> CommandResult:
        args = _split(self.config.index_args)
        return self.ctx.cli("index", "--max_chunk_size", "2000", *args, timeout_s=INDEX_LIMIT_S)

    def search(self, facts: Sequence[Fact], args: str = "") -> SearchRun:
        questions = {fact.id: fact.question for fact in facts}
        return search_questions(self.ctx, questions, K, _split(args), scope="Bonuses")

    def found_after_rebuild(self, facts: Sequence[Fact]) -> list[Fact]:
        """Return the facts a new index finds. The others are missed by the ranking."""
        self.ctx.ws.reset_index()
        if not _good(self.index()):
            return []
        results = self.search(facts).results
        return [fact for fact in facts if is_hit(fact, results.get(fact.id, []), K)]

    def default_meaning(self) -> int:
        """Return how many facts the default search finds by their meaning."""
        if self._default is None:
            self._default = self.search(self.meaning.facts)
        return _hits(self.meaning.facts, self._default)


def _hits(facts: Sequence[Fact], run: SearchRun, k: int = K) -> int:
    return sum(is_hit(fact, run.results.get(fact.id, []), k) for fact in facts)


def _good(ran: CommandResult) -> bool:
    return ran.returncode == 0 and ran.clean


def bonus(ctx: RunContext) -> Iterator[CheckResult]:
    wanted = _wanted(ctx.config.bonus)
    if not any(wanted.values()):
        for name in TITLES:
            yield _skipped(ctx, name)
        return
    ctx.ws.activate("small")
    with ctx.ws.index_copy():
        world = _Bonus(ctx)
        world.write(world.exact.files | world.meaning.files)
        ctx.ws.reset_index()
        problem = ""
        try:
            world.indexed = world.index()
            if not _good(world.indexed):
                problem = f"index failed: {ended(world.indexed)}"
        except ArgumentError as error:
            problem = str(error)
        for name, check in CHECKS.items():
            if not wanted[name]:
                yield _skipped(ctx, name)
            elif problem:
                yield _result(ctx, name, Status.FAIL, problem, world.indexed)
            else:
                try:
                    yield check(world)
                except ArgumentError as error:
                    yield _result(ctx, name, Status.FAIL, str(error))


def _skipped(ctx: RunContext, name: str) -> CheckResult:
    found = "You entered nothing for this bonus on the start page."
    return _result(ctx, name, Status.SKIPPED, found)


def _result(
    ctx: RunContext,
    name: str,
    status: Status,
    found: str,
    ran: CommandResult | None = None,
    expected: str = "",
) -> CheckResult:
    return ctx.result(
        f"bonus.{name}",
        TITLES[name],
        status,
        ran=ran,
        mandatory=False,
        subject_ref="IX",
        expected=expected,
        found=found,
    )


# --- Semantic and hybrid -----------------------------------------------------------


def _semantic(world: _Bonus) -> CheckResult:
    facts = world.meaning.facts
    run = world.search(facts, world.config.semantic.search_args)
    expected = "At least half of the questions that share no word with their fact"
    if not _good(run.ran):
        return _result(world.ctx, "semantic", Status.FAIL, ended(run.ran), run.ran, expected)
    found, default = _hits(facts, run), world.default_meaning()
    good = found >= MEANING_BAR * len(facts) and found >= default
    text = f"{found} of {len(facts)}, default search {default}"
    status = Status.PASS if good else Status.FAIL
    return _result(world.ctx, "semantic", status, text, run.ran, expected)


def _hybrid(world: _Bonus) -> CheckResult:
    args = world.config.hybrid.search_args
    exact = [fact for fact in world.exact.facts if not fact.many_bytes]
    run = world.search([*exact, *world.meaning.facts], args)
    expected = (
        "80% of made-up facts in docs and 50% in code, "
        "and at least as many by meaning as the default search"
    )
    if not _good(run.ran):
        return _result(world.ctx, "hybrid", Status.FAIL, ended(run.ran), run.ran, expected)
    good = True
    parts = []
    for kind, bar in BARS.items():
        facts = [fact for fact in exact if fact.kind == kind]
        hits = _hits(facts, run, 5)
        good = good and hits / len(facts) >= bar
        parts.append(f"{hits} of {len(facts)} in {kind}")
    meaning, default = _hits(world.meaning.facts, run), world.default_meaning()
    parts.append(f"{meaning} by meaning, default search {default}")
    status = Status.PASS if good and meaning >= default else Status.FAIL
    return _result(world.ctx, "hybrid", status, ", ".join(parts), run.ran, expected)


# --- Incremental and caching ---------------------------------------------------------


def incremental_status(problems: Sequence[str], first: float, second: float) -> tuple[Status, str]:
    """Judge what was found after changes and, for slow projects, the time."""
    times = f"{first:.0f} seconds at first, {second:.0f} seconds after the changes"
    if problems:
        return Status.FAIL, ". ".join(problems)
    if first < SPEED_COUNTS_AFTER_S:
        return Status.PASS, f"All changes were found. Too quick to compare: {times}"
    return (Status.PASS if second < first else Status.FAIL), times


def _incremental(world: _Bonus) -> CheckResult:
    """Edit, add and delete one file each, then index again."""
    ctx = world.ctx
    assert world.indexed is not None
    first = world.indexed.duration_s
    expected = "Finds an edited and a new file, forgets a deleted one, and is faster"
    plain = [fact for fact in world.exact.facts if fact.kind == "docs" and not fact.many_bytes]
    other = world.other_facts()
    fresh = [fact for fact in other.facts if fact.kind == "docs" and not fact.many_bytes]
    changed, deleted = plain[0], plain[1]
    edited = fresh[0].model_copy(update={"file_path": changed.file_path})
    added = fresh[1]
    with _undone(world, [changed.file_path, deleted.file_path], [added.file_path]):
        world.write(
            {
                changed.file_path: other.files[fresh[0].file_path],
                added.file_path: other.files[added.file_path],
            }
        )
        (ctx.ws.root / deleted.file_path).unlink()
        ran = world.index()
        if not _good(ran):
            return _result(ctx, "incremental", Status.FAIL, ended(ran), ran, expected)
        run = world.search([edited, added, deleted])
        found = run.results
        problems = []
        missed = [fact for fact in (edited, added) if not is_hit(fact, found.get(fact.id, []), K)]
        blamed = world.found_after_rebuild(missed) if missed else []
        if edited in blamed:
            problems.append("The edited file still has its old content")
        if added in blamed:
            problems.append("The new file was not found")
        if any(source.file_path == deleted.file_path for all in found.values() for source in all):
            problems.append("The deleted file is still returned")
        status, text = incremental_status(problems, first, ran.duration_s)
        if not problems and len(missed) == 2:
            status, text = Status.MANUAL, UNCLEAR
    return _result(ctx, "incremental", status, text, ran, expected)


class _undone:
    """Put changed files back and index again, so that later checks start equal."""

    def __init__(self, world: _Bonus, changed: Sequence[str], added: Sequence[str]) -> None:
        self._world = world
        self._changed = changed
        self._added = added

    def __enter__(self) -> None:
        pass

    def __exit__(self, *_: object) -> None:
        world = self._world
        for name in self._added:
            (world.ctx.ws.root / name).unlink(missing_ok=True)
        world.write({name: world.exact.files[name] for name in self._changed})
        world.ctx.ws.reset_index()
        world.index()


def cache_status(first: float, repeats: Sequence[float]) -> tuple[Status, str]:
    """Judge the time saved. Starting Python can hide a real cache."""
    usual = median(repeats)
    text = f"{first:.1f} seconds at first, then {usual:.1f}"
    if 1 - usual / first >= CACHE_GAIN:
        return Status.PASS, text
    return Status.MANUAL, f"{text}. No clear gain, so show your cache in the code"


def _caching(world: _Bonus) -> CheckResult:
    ctx = world.ctx
    expected = "The same results faster, and new results after the file changed"
    facts = [fact for fact in world.exact.facts if fact.kind == "docs" and not fact.many_bytes]
    world.search([facts[0]])  # Fills the caches of the operating system.
    for fact in facts[2:]:
        start = world.search([fact])
        if not _good(start.ran) or is_hit(fact, start.results.get(fact.id, []), K):
            break
    else:
        return _result(ctx, "caching", Status.MANUAL, UNCLEAR, start.ran, expected)
    runs = [start, *(world.search([fact]) for _ in range(3))]
    bad = next((run for run in runs if not _good(run.ran)), None)
    if bad:
        return _result(ctx, "caching", Status.FAIL, ended(bad.ran), bad.ran, expected)
    if any(run.results != runs[0].results for run in runs):
        found = "A repeated question gave other results"
        return _result(ctx, "caching", Status.FAIL, found, runs[-1].ran, expected)

    # The fact moves far down in its file, so an old result has the wrong range.
    more = "This paragraph only makes the file longer.\n\n" * 100
    moved = fact.model_copy(update={"first": fact.first + len(more), "last": fact.last + len(more)})
    with _undone(world, [fact.file_path], []):
        world.write({fact.file_path: more + world.exact.files[fact.file_path]})
        ran = world.index()
        if not _good(ran):
            return _result(ctx, "caching", Status.FAIL, ended(ran), ran, expected)
        after = world.search([fact])
        sources = after.results.get(fact.id, [])
        if is_hit(moved, sources, K):
            status, text = cache_status(
                runs[0].ran.duration_s, [run.ran.duration_s for run in runs[1:]]
            )
        elif after.results == runs[0].results or world.found_after_rebuild([moved]):
            status, text = Status.FAIL, "After the file changed, the old result came back"
        else:
            status, text = Status.MANUAL, UNCLEAR
    return _result(ctx, "caching", status, text, after.ran, expected)


# --- HTTP --------------------------------------------------------------------------


def _server(ctx: RunContext, command: str) -> StudentServer:
    port = free_port()
    argv = ["uv", "run", "python", "-m", "src", *_split(command.replace("{port}", str(port)))]
    ctx.emit(Event(kind="output", payload={"command": [*argv]}))
    return StudentServer(argv, ctx.ws.root, student_env(ctx.config.cache_dir), port)


def _expect_ok(reply: Reply, what: str) -> None:
    if reply.status != 200:
        raise ServerError(f"{what} got status {reply.status}: {reply.text[:200]}")


def _http(world: _Bonus) -> CheckResult:
    ctx, http = world.ctx, world.config.http
    facts = [fact for fact in world.exact.facts if not fact.many_bytes]
    results = world.search(facts).results
    # A fact the search itself misses would say nothing about the API.
    fact = next((f for f in facts if is_hit(f, results.get(f.id, []))), facts[0])
    good = {http.query_field: fact.question, http.k_field: 5}
    file = Path(fact.file_path).name

    def talk(server: StudentServer) -> None:
        server.wait_until_ready(READY_LIMIT_S)
        reply = server.post(http.search_path, good, SEARCH_LIMIT_S)
        _expect_ok(reply, "A search")
        if file not in reply.text:
            raise ServerError(f"A search did not return {fact.file_path}")
        bad_requests: tuple[tuple[str, object], ...] = (
            ("Broken JSON", b'{"query": '),
            ("An empty question", {**good, http.query_field: ""}),
            ("k = 0", {**good, http.k_field: 0}),
        )
        for name, body in bad_requests:
            reply = server.post(http.search_path, body, SEARCH_LIMIT_S)
            if reply.status >= 500:
                raise ServerError(f"{name} caused status {reply.status}")
            if name == "k = 0" and "data/raw/" in reply.text:
                raise ServerError("It returned sources although k is 0")
        reply = server.post(http.answer_path, good, ANSWER_LIMIT_S)
        _expect_ok(reply, "An answer")
        if not reply.text.strip():
            raise ServerError("The answer is empty")
        _expect_ok(server.post(http.search_path, good, SEARCH_LIMIT_S), "A search at the end")

    with _server(ctx, http.command) as server:
        try:
            talk(server)
            status, found = Status.PASS, "It returned the right file, one answer and no crash"
        except ServerError as error:
            status, found = Status.FAIL, str(error)
        output = server.output
    return ctx.result(
        "bonus.http",
        TITLES["http"],
        status,
        mandatory=False,
        subject_ref="IX",
        command=server.argv,
        output=output,
        expected="Finds a made-up fact, answers, and survives broken JSON, no question and k=0",
        found=found,
    )


CHECKS: dict[str, Callable[[_Bonus], CheckResult]] = {
    "semantic": _semantic,
    "hybrid": _hybrid,
    "incremental": _incremental,
    "caching": _caching,
    "http": _http,
}


# --- Trying a command from the start page ----------------------------------------------


def try_bonus(ctx: RunContext, config: BonusConfig, form: Form) -> Tried:
    """Run the command for one bonus once on the small corpus."""
    ctx.ws.activate("small")
    try:
        ran = ctx.cli(
            "index",
            "--max_chunk_size",
            "2000",
            *_split(config.index_args),
            timeout_s=INDEX_LIMIT_S,
        )
        if not _good(ran):
            return _tried(ran)
        if form == "http":
            return _try_http(ctx, config)
        args = _split(getattr(config, form).search_args)
        return _tried(
            ctx.cli("search", TRIED_QUESTION, "--k", "5", *args, timeout_s=ANSWER_LIMIT_S)
        )
    except ArgumentError as error:
        return Tried(ok=False, problem=str(error))


def _tried(ran: CommandResult) -> Tried:
    good = _good(ran)
    problem = "" if good else ended(ran)
    return Tried(ok=good, command=ran.argv, output=ran.output, problem=problem)


def _try_http(ctx: RunContext, config: BonusConfig) -> Tried:
    http = config.http
    with _server(ctx, http.command) as server:
        try:
            server.wait_until_ready(READY_LIMIT_S)
            body = {http.query_field: TRIED_QUESTION, http.k_field: 5}
            reply = server.post(http.search_path, body, SEARCH_LIMIT_S)
            _expect_ok(reply, f"POST {http.search_path}")
        except ServerError as error:
            output = server.output
            return Tried(ok=False, command=server.argv, output=output, problem=str(error))
        return Tried(ok=True, command=server.argv, output=f"{server.output}\n{reply.text}")
