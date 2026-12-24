# RAG Defense Rehearsal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Docker web tool that rehearses the defense of the 42 project "RAG against the machine" and says ready, not ready or incomplete.

**Architecture:** A plain Python library runs the checks as generators of `CheckResult`. A worker takes runs from a SQLite queue, runs them and saves every result and event. A FastAPI app serves the API, a server-sent event stream and the built React page. The path from page to worker is finished first (Tasks 1-7), then each section is added to the running tool.

**Tech Stack:** Python 3.12, uv, pydantic 2, FastAPI, SQLAlchemy 2, Alembic, pytest, ruff, mypy; React, TypeScript, Vite, Tailwind, TanStack Query, Vitest, Playwright; Docker Compose; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md`, with the look in `2026-12-24-look-mockup.html` beside it. Read both first.

## Global Constraints

- Push only to `jasuoh/RAG-tester`. Work happens directly on `main` (owner's decision). No pull requests unless the owner asks.
- No files in `.github/workflows/` until the owner asks for them again (no Actions budget, failed runs send emails). All checks run locally; Tasks 6, 7, 17 and 18 skip their workflow parts.
- Commits carry only the owner's git identity: no co-author, session or tool lines, no model names.
- Never import student code; read its source with `ast` only. Never write to the student's folder.
- Never commit 42's datasets, corpus or moulinette. Fixtures are written by us.
- Web UI only. `make` is the only terminal step for users.
- Only `127.0.0.1:4242` is published. The Docker socket is never mounted. All capabilities are dropped.
- Subject limits: sources at most 2000 characters; IoU >= 0.05; recall@5 >= 0.80 docs, >= 0.50 code.
- Index time: pass <= 5 min, warn <= 10 min, fail above. Search per 200 questions: pass <= 90 s, warn <= 180 s, fail above.
- Quick is about 10 minutes, Full under 35. The whole corpus is indexed at most twice per run.
- Page: no blue, text contrast >= 4.5:1, works at 390 px, fonts served locally, no animation library.
- `ruff check`, `ruff format --check`, `mypy --strict` and all tests pass before every commit.
- From Task 6 on, each task ends by sending the owner a screenshot of the real running tool (2x scale), never a mockup.

## Review Focus

1. **A project that indexes only useful folders** (the subject allows it): facts must be planted only where real sources live, so it is not failed unfairly. Task 9.
2. **A project path with spaces or accents:** must work from `make run` to the report. Tasks 3 and 7.
3. **A project with no git repo or no commit:** one clear failed check saying what to do, not a tester crash. Task 3.
4. **Huge or non-UTF-8 output from a command:** kept readable, cut in the middle at 200,000 characters, memory stays bounded. Task 3.
5. **Disk full, or goinfre wiped during a run:** the run ends as interrupted with the reason, and Continue works. Task 15.

## Decisions made in this plan

- **Where facts go:** folders that hold sources named in the public answered datasets; without those, folders under `docs/` (Markdown) and `vllm/` (Python).
- **Stale index check:** the spec asks to clean and index again when facts are missing, but also allows only two whole-corpus passes. The extra pass therefore uses the small slice.
- **One clone, switched data:** the clone keeps one virtualenv. Its `data/` folder is swapped by renaming between `full` and `slice`, which avoids installing torch twice.
- **One Docker image** for both services, started with different commands.
- **Any printed traceback fails**, even with exit code 0, because the owner asked for "no traceback ever".

## File Structure

```
backend/
  pyproject.toml, uv.lock, alembic/
  src/rag_tester/
    core/      models.py verdict.py process.py workspace.py context.py engine.py
               schemas.py recall.py corpus.py seeds.py
    sections/  setup.py index.py public.py planted.py edge.py answers.py
               fuzz.py open_data.py bonus.py
    planting/  facts.py templates.py semantic_pairs.py
    store/     tables.py repo.py
    worker/    main.py
    api/       main.py routes.py events.py uploads.py
  tests/       mirrors the package
fixtures/
  student/     correct fake project (a real uv project)
  variants.toml  broken variants, as text replacements, with the check that must catch each
  make_data.py   writes the mini corpus and mini public datasets
frontend/      src/{api,components,pages,styles}, tests/, e2e/
docker/        Dockerfile, compose.yaml, prepare.sh
.github/       workflows, templates, dependabot.yml
.agents/skills/  copied skills and our two own
Makefile AGENTS.md CLAUDE.md GLOSSARY.md CHANGELOG.md CONTRIBUTING.md LICENSE README.md
```

`core`, `sections` and `planting` never import from `store`, `worker` or `api`.

---

### Task 1: Core models, verdict and the first CI check

**Files:**
- Create: `backend/pyproject.toml`, `core/models.py`, `core/verdict.py`, `core/seeds.py`, `.github/workflows/checks.yml`, `LICENSE` (MIT, holder `jasuoh`), `AGENTS.md`, `CLAUDE.md`, `.gitignore`
- Test: `backend/tests/core/test_models.py`, `test_verdict.py`, `test_seeds.py`

**Interfaces:**
- Produces:

```python
class Status(StrEnum): PASS, FAIL, WARN, MANUAL, SKIPPED      # lower-case values
class Section(StrEnum):  # run order
    SETUP, INDEX, PUBLIC, PLANTED, EDGE, ANSWERS, FUZZ, OPEN_DATA, BONUS
class Mode(StrEnum): QUICK, FULL
class Verdict(StrEnum): READY, NOT_READY, INCOMPLETE

class CheckResult(BaseModel):
    id: str                      # "setup.models", stable and unique in a run
    section: Section
    title: str
    status: Status
    mandatory: bool = True
    subject_ref: str = ""        # "V.4", "VI.6"
    expected: str = ""
    found: str = ""
    command: list[str] | None = None
    output: str = ""
    duration_s: float = 0.0
    details: dict[str, JsonValue] = {}

def verdict(results: Iterable[CheckResult]) -> Verdict
def rng_for(seed: int, purpose: str) -> random.Random
def new_seed() -> int            # 0..999_999
```

- [ ] **Step 1: Write the failing tests**

```python
def test_ready_when_all_mandatory_pass(): assert verdict([r(PASS), r(WARN), r(MANUAL)]) == READY
def test_failure_beats_skipped(): assert verdict([r(FAIL), r(SKIPPED)]) == NOT_READY
def test_mandatory_skip_is_incomplete(): assert verdict([r(PASS), r(SKIPPED)]) == INCOMPLETE
def test_bonus_never_changes_verdict():
    assert verdict([r(PASS), r(FAIL, mandatory=False), r(SKIPPED, mandatory=False)]) == READY
def test_no_results_is_incomplete(): assert verdict([]) == INCOMPLETE
def test_purposes_are_independent():
    assert rng_for(7, "facts").random() == rng_for(7, "facts").random()
    assert rng_for(7, "facts").random() != rng_for(7, "fuzz").random()
```

- [ ] **Step 2:** Run `cd backend && uv run pytest`. Expected: FAIL, import errors.
- [ ] **Step 3: Implement.** `rng_for` seeds `random.Random(f"{seed}:{purpose}")`.
- [ ] **Step 4:** Run `uv run pytest && uv run ruff check && uv run ruff format --check && uv run mypy --strict src`. Expected: all pass.
- [ ] **Step 5: Write `AGENTS.md`** with the commands above, the layout, and every line of Global Constraints; `CLAUDE.md` contains only `@AGENTS.md`. `checks.yml` runs Step 4 on push and pull request with `permissions: contents: read`.
- [ ] **Step 6: Commit** `Add core models, verdict and CI checks`.

### Task 2: Correct fake project, mini data and broken variants

**Files:**
- Create: `fixtures/student/{pyproject.toml,uv.lock,Makefile,README.md,.gitignore,src/__init__.py,src/__main__.py,src/models.py,src/engine.py}`, `fixtures/make_data.py`, `fixtures/variants.toml`, `backend/tests/fixtures.py`
- Test: `backend/tests/test_fixtures.py`

**Interfaces:**
- Produces:

```python
# fixtures/make_data.py
def make_data(target: Path) -> None
    # target/vllm-0.10.1/{docs,vllm}/..., 60 files, fixed seed
    # target/{Unanswered,Answered}Questions/dataset_{docs,code}_public.json, 10 questions each
# backend/tests/fixtures.py
def make_student(target: Path, variant: str | None = None) -> Path   # committed git repo
def variant_names() -> list[str]
def expected_failure(variant: str) -> tuple[str, Status]             # check id, status
```

- The fake project depends only on `pydantic`, `fire`, `tqdm`, `flake8`, `mypy`. It uses its own BM25, two chunkers, and supports `--method lexical|semantic|hybrid`, incremental indexing, a query cache and `serve --port` (standard library). `answer` returns the best matching sentence of the top source, so no model is needed. README and config name `Qwen/Qwen3-0.6B`. Its semantic mode maps words through `src/concepts.json`, filled in Task 14.
- `variants.toml` entries: `file`, `old`, `new`, `check`, `status`. Applying one must fail loudly if `old` is not found exactly once.

| Variant | Caught by | Status |
|---|---|---|
| `missing_make_rule` | `setup.makefile` | fail |
| `missing_model` | `setup.models` | fail |
| `no_fire` | `setup.fire` | fail |
| `long_sources` | `public.format` | fail |
| `wrong_prefix` | `public.format` | fail |
| `hardcoded_answers` | `planted.exact` | fail |
| `byte_offsets` | `planted.offsets` | fail |
| `stale_index` | `planted.stale` | warn |
| `ignored_chunk_size` | `edge.chunk_size` | fail |
| `traceback_on_bad_json` | `edge.dataset.malformed` | fail |
| `k_zero_returns_sources` | `edge.k.zero` | fail |
| `empty_answers` | `answers.planted` | fail |
| `stale_query_cache` | `bonus.caching` | fail |

- [ ] **Step 1: Write the failing tests**

```python
def test_fake_project_runs(tmp_path):  # index, search_dataset, evaluate via uv run
    assert recall_printed_at_5 >= 0.8 and "Traceback" not in output
def test_fake_project_lints(): assert run("make", "lint").returncode == 0
@pytest.mark.parametrize("v", variant_names())
def test_variant_applies(v): assert make_student(tmp, v) differs from make_student(tmp2)
def test_mini_answers_point_at_real_text(): # every source range lies inside its file
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement** the fake project, generator and variants.
- [ ] **Step 4:** Run them. Expected: PASS. Confirm with `git grep -il moulinette fixtures` that only our own text matches.
- [ ] **Step 5: Commit** `Add a correct fake project and broken variants`.

### Task 3: Process runner, workspace and the Setup section

**Files:**
- Create: `core/process.py`, `core/workspace.py`, `core/context.py`, `core/corpus.py`, `sections/setup.py`
- Test: `tests/core/test_process.py`, `test_workspace.py`, `test_corpus.py`, `tests/sections/test_setup.py`

**Interfaces:**
- Consumes: Task 1 models, Task 2 fixtures.
- Produces:

```python
class CommandResult(BaseModel):
    argv: list[str]; returncode: int | None; output: str
    duration_s: float; timed_out: bool; cancelled: bool
    @property
    def traceback(self) -> bool       # a line containing "Traceback (most recent call last)"
    @property
    def crashed(self) -> bool         # returncode < 0 or in {132, 134, 135, 136, 137, 139}
    @property
    def clean(self) -> bool           # not traceback, crashed or timed_out

def run_command(argv: Sequence[str], cwd: Path, timeout_s: float, env: Mapping[str, str],
                on_output: Callable[[str], None] | None = None,
                cancel: threading.Event | None = None) -> CommandResult

class DataFiles(BaseModel):           # each None when not found
    corpus: Path | None; docs_unanswered: Path | None; docs_answered: Path | None
    code_unanswered: Path | None; code_answered: Path | None; moulinette: Path | None
def find_data(roots: Sequence[Path]) -> DataFiles      # first root wins

class Workspace:
    root: Path                         # the clone
    @classmethod
    def create(cls, project: Path, work_dir: Path) -> "Workspace"   # raises ProjectError
    def add_data(self, name: str, corpus: Path, files: DataFiles) -> None
    def activate(self, name: Literal["full", "slice"]) -> None      # swaps data/ by rename
    def reset_index(self) -> None      # empties data/processed
    @contextmanager
    def index_copy(self) -> Iterator[None]   # restores data/ afterwards

class RunConfig(BaseModel):
    project: Path; data_roots: list[Path]; work_dir: Path; cache_dir: Path
    seed: int; mode: Mode; sections: list[Section]; bonus: BonusConfig = BonusConfig()
class RunContext:
    config: RunConfig; data: DataFiles; ws: Workspace; cancel: threading.Event
    def cli(self, command: str, *args: str, timeout_s: float = 60, timed: bool = False) -> CommandResult
    def result(self, id: str, title: str, status: Status, **fields) -> CheckResult

SectionFn = Callable[[RunContext], Iterator[CheckResult]]
def setup(ctx: RunContext) -> Iterator[CheckResult]
```

- `cli` runs `uv run python -m src <command> <args>` from the clone root. `timed=True` announces the measurement so the page stops its animation.
- Default time limits: single search 60 s, single answer 180 s, `uv sync` 1200 s, lint 300 s.
- Slice: 300 corpus files chosen by `rng_for(seed, "slice")` from the folders in "Where facts go", or all when fewer.

- [ ] **Step 1: Write the failing runner and workspace tests**

```python
def test_timeout_kills_children(): # a shell that starts `sleep 60` leaves no process behind
def test_output_is_bounded(): # 50 MB printed -> len(output) <= 200_000, start and end kept
def test_invalid_utf8_is_replaced(): assert "\ufffd" in run(b"\xff").output
def test_own_virtualenv_is_hidden(): assert "VIRTUAL_ENV" not in child_env
def test_cancel_stops_quickly(): assert elapsed < 2 and result.cancelled
def test_clones_last_commit_only(): # uncommitted edit is absent and reported
def test_path_with_spaces_and_accents(): Workspace.create(tmp / "mon projet é", work)
@pytest.mark.parametrize("state", ["no_git", "no_commit"])
def test_unusable_project(state): with raises(ProjectError, match="commit")
def test_index_copy_restores(): # file deleted inside the block exists after it
def test_find_data_prefers_project(): # same name in two roots -> first root
def test_find_data_in_ignored_folder(): # data/ in .gitignore is still searched
```

- [ ] **Step 2: Write the failing Setup tests**

```python
def test_correct_project_has_no_failures(): assert statuses(setup(ctx)).isdisjoint({FAIL})
def test_model_through_another_model(): # class MinimalAnswer(MinimalSearchResults) passes
def test_model_in_nested_package(): # src/a/b/models.py passes
@pytest.mark.parametrize("variant", ["missing_make_rule", "missing_model", "no_fire"])
def test_variant_is_caught(variant): assert result(check).status == FAIL
def test_self_written_bm25_only_warns(): assert result("setup.lexical").status == WARN  # no sign found
def test_readme_first_line_accepts_both_italics(): # *This ...* and _This ..._
```

- [ ] **Step 3:** Run them. Expected: FAIL.
- [ ] **Step 4: Implement.** Start each command in its own session and kill the process group. Check ids: `setup.project`, `setup.files`, `setup.makefile`, `setup.install`, `setup.lint`, `setup.models`, `setup.fire`, `setup.moulinette_use`, `setup.readme_first_line` (fail); `setup.uncommitted`, `setup.lexical`, `setup.tqdm`, `setup.docstrings`, `setup.readme_sections`, `setup.model_name`, `setup.large_files` (warn). Models are compared by name and field names from the subject's VI.4, following base classes across files.
- [ ] **Step 5:** Run them. Expected: PASS.
- [ ] **Step 6: Commit** `Run student projects in a clone and check their setup`.

### Task 4: Engine, SQLite store and worker

**Files:**
- Create: `core/engine.py`, `store/tables.py`, `store/repo.py`, `worker/main.py`, `alembic/`
- Test: `tests/core/test_engine.py`, `tests/store/test_repo.py`, `tests/worker/test_worker.py`

**Interfaces:**
- Consumes: `RunContext`, `SectionFn`, `verdict`.
- Produces:

```python
class Event(BaseModel):
    kind: Literal["section", "check", "output", "timing", "progress", "state"]
    payload: dict[str, JsonValue]
SECTIONS: dict[Section, SectionFn]
def run_rehearsal(config: RunConfig, emit: Callable[[Event], None], cancel: threading.Event,
                  done: Mapping[Section, list[CheckResult]] = {}) -> Verdict

class RunState(StrEnum): QUEUED, RUNNING, FINISHED, CANCELLED, INTERRUPTED
class Repo:
    def create_run(self, config: RunConfig) -> int
    def claim_next(self) -> Run | None              # atomic, one running run at most
    def add_event(self, run_id: int, event: Event) -> int
    def events_after(self, run_id: int, event_id: int) -> list[StoredEvent]
    def finished_sections(self, run_id: int) -> dict[Section, list[CheckResult]]
    def request_cancel(self, run_id: int) -> None
    def requeue(self, run_id: int) -> None          # Continue, same seed
    def mark_running_as_interrupted(self) -> None   # worker start
```

- Tables: `runs` (config, seed, mode, state, commit, verdict, reason, times), `sections` (state, times), `checks` (order, payload), `events` (increasing id). SQLite uses `journal_mode=DELETE` and `busy_timeout=5000`, because two containers open the file.
- An exception inside a section becomes a `skipped` result `<section>.tester_error` with the tester's own traceback, so our bug never counts as the student's failure.
- If `setup.project` or `setup.install` fails, later sections are skipped with that reason.

- [ ] **Step 1: Write the failing tests**

```python
def test_sections_run_in_order()
def test_section_bug_is_not_a_student_failure(): assert status == SKIPPED and v == INCOMPLETE
def test_failed_install_skips_the_rest(): assert verdict == NOT_READY
def test_finished_sections_are_not_repeated(): # done={SETUP: [...]} -> setup function not called
def test_only_one_run_is_claimed(): # two threads, two queued runs -> one Run, one None
def test_results_survive_kill(): # SIGKILL the worker mid-run, restart -> INTERRUPTED, checks kept
def test_cancel_from_another_process(): assert state == CANCELLED within 5 s
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** The worker polls the queue and the cancel flag every 0.5 s. `output` events are sent at most twice a second.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Add the engine, the run store and the worker`.

### Task 5: API and live events

**Files:**
- Create: `api/main.py`, `api/routes.py`, `api/events.py`
- Test: `tests/api/test_routes.py`, `test_events.py`

**Interfaces:**
- Consumes: `Repo`, `find_data`, `RunConfig`.
- Produces:

| Route | Returns |
|---|---|
| `GET /api/project` | name, commit, commit time, uncommitted count, data files found, free and needed bytes, load, prefilled bonus form |
| `POST /api/runs` `{mode, sections?, seed?, bonus}` | `201 {id}`; `409` while one is queued or running |
| `GET /api/runs`, `GET /api/runs/{id}` | summaries; run with sections and checks |
| `POST /api/runs/{id}/cancel`, `/continue` | `202`; `409` if the state does not allow it |
| `GET /api/runs/{id}/events` | server-sent events; honours `Last-Event-ID` |

- [ ] **Step 1: Write the failing tests**

```python
def test_second_run_is_refused(): assert post().status_code == 409
def test_seed_is_generated_and_returned()
def test_stream_resumes(): # Last-Event-ID: 3 -> first event id is 4
def test_stream_ends_after_final_state()
def test_foreign_origin_is_refused(): assert post(headers={"Origin": "http://evil.test"}).status_code == 403
def test_unknown_host_is_refused(): assert get(headers={"Host": "evil.test"}).status_code == 400
def test_low_disk_blocks_start(): assert post().status_code == 507
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Allowed hosts are `localhost:4242` and `127.0.0.1:4242`. The app serves `frontend/dist` for all other paths.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Add the API with live events`.

### Task 6: The page: start, live and report

**Files:**
- Create: `frontend/` with `src/styles/theme.css`, `src/api/{schema.ts,client.ts,useRunEvents.ts}`, `src/components/{Glass,SectionList,FactBall,CommandBox,StatusIcon,EffectsSwitch}.tsx`, `src/pages/{Start,Live,Report}.tsx`
- Modify: `.github/workflows/checks.yml` (lint, types, tests, build)
- Test: `frontend/tests/*.test.tsx`, `frontend/e2e/rehearsal.spec.ts`

**Interfaces:**
- Consumes: the routes of Task 5; `schema.ts` is generated by `openapi-typescript`, and CI fails if it is out of date.
- Produces: `<FactBall facts={("open"|"found"|"missed")[]} paused={boolean} />`, `useRunEvents(runId): RunView`, and CSS variables taken from the mockup.

- [ ] **Step 1: Write the failing component tests**

```tsx
it("stops the ball while timing is active")          // no requestAnimationFrame scheduled
it("stops the ball for prefers-reduced-motion")
it("removes blur when effects are off")
it("shows a word or icon next to every status colour")
it("reconnects with the last event id")
it("keeps contrast of 4.5 for every text token on both themes")  // computed from theme.css
```

- [ ] **Step 2: Write the failing browser test:** with app and worker running on the fake project, start a rehearsal, see `Setup` finish on the live page and `Ready` or `Not ready yet` on the report. Repeat with `missing_make_rule` and see `setup.makefile` with its output. At 390 px, `scrollWidth <= 390` on all three pages.
- [ ] **Step 3:** Run `npm test` and `npx playwright test --trace off`. Expected: FAIL.
- [ ] **Step 4: Implement** the pages after the mockup. Darken the light theme's amber text. Fonts come from `@fontsource-variable/instrument-sans` and `@fontsource/commit-mono`. The verdict page never shows bonus results as part of the verdict.
- [ ] **Step 5:** Run both. Expected: PASS.
- [ ] **Step 6: Commit** `Add the start, live and report pages`. Send screenshots of the three real pages.

### Task 7: Docker, Makefile and goinfre storage

**Files:**
- Create: `docker/Dockerfile`, `docker/compose.yaml`, `docker/prepare.sh`, `Makefile`, `README.md`
- Modify: `.github/workflows/checks.yml` (build the image, start it, run the browser test against it)
- Test: `docker/tests/test_prepare.py` (runs the script with a fake `docker` and fake folders)

**Interfaces:**
- Produces: `make run|stop|clean|fclean|re|lint|test`; `.env` with `PROJECT`, `DATA`, `STORAGE_DIR`, `RUN_UID`, `RUN_GID`; container folders `/project` and `/data` (read-only), `/storage`, `/reports`.

**Before Step 1:** this cloud environment blocks image downloads. Call `get_environment`, then `update_environment` with `add_allowed_hosts` for the hosts the pull names as refused (seen so far: `auth.docker.io`, `pkg-containers.githubusercontent.com`). Read the Docker section of `/root/.ccr/README.md`. If the owner declines, the GitHub workflow is the proof for this task.

- [ ] **Step 1: Write the failing script tests**

```python
def test_storage_order(): # STORAGE_DIR, /goinfre/$USER, ~/goinfre, then ~/.cache with a warning
def test_rootless_uses_container_root(): assert env["RUN_UID"] == "0"
def test_normal_docker_uses_own_uid(): assert env["RUN_UID"] == str(os.getuid())
def test_docker_folder_in_home_stops(): assert code != 0 and "data-root" in out
def test_linked_data_is_mounted(): # data -> /goinfre/x/data adds that target read-only
def test_broken_link_is_reported_not_fatal()
def test_project_path_with_spaces(): # survives .env and compose
def test_missing_project_explains_usage(): assert "make run PROJECT=" in out
def test_project_is_remembered(): # second run without PROJECT works
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Ubuntu 24.04 image with `git`, `make`, `uv` and Node only in the build stage. `cap_drop: [ALL]`, `no-new-privileges`, port `127.0.0.1:4242:4242`. `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`, `HF_HOME`, clones and database under `/storage`; uv may download the Python version a project asks for. Links are resolved inside the container at the same path they point to. `fclean` asks first and keeps `reports/`; both clean targets delete through a container.
- [ ] **Step 4:** Run `make run PROJECT=<fake project in a folder with a space>`, the browser test, `make stop`, `make run` (history is still there), `make clean`, `make fclean`. Expected: all work, the fake project folder is unchanged (`git status` clean and file hashes equal).
- [ ] **Step 5: Commit** `Run everything in Docker with storage on goinfre`. Send a screenshot of the page served by the container.

### Task 8: Index and public questions

**Files:**
- Create: `core/schemas.py`, `core/recall.py`, `sections/index.py`, `sections/public.py`
- Test: `tests/core/test_recall.py`, `test_schemas.py`, `tests/sections/test_index.py`, `test_public.py`

**Interfaces:**
- Produces:

```python
class Source(BaseModel): file_path: str; first_character_index: int; last_character_index: int
class SearchFile(BaseModel)     # search_results, k; extra fields allowed
class AnswerFile(BaseModel)
def iou(a: Source, b: Source) -> float                 # 0.0 for different files
def recall_at_k(results: Mapping[str, list[Source]], truth: Mapping[str, list[Source]], k: int) -> float
def check_search_file(path: Path, questions: Mapping[str, str], k: int, root: Path) -> list[str]  # problems
def time_status(seconds: float, warn_after: float, fail_after: float) -> Status
def search_questions(ctx: RunContext, questions: Mapping[str, str], k: int, extra: Sequence[str] = ()) -> SearchRun
    # writes a dataset with random file name, runs search_dataset, returns result, sources by id, problems
def index(ctx) -> Iterator[CheckResult]; def public(ctx) -> Iterator[CheckResult]
```

- [ ] **Step 1: Write the failing tests**

```python
def test_iou_threshold(): # 100 of 2000 characters shared -> 0.05 counts, 99 does not
def test_recall_is_mean_share_per_question(): # one of two sources found -> 0.5
@pytest.mark.parametrize("problem", ["missing id", "duplicate id", "changed question", "wrong k",
    "more than k sources", "unknown path", "path outside data/raw", "range past end",
    "reversed range", "2001 characters"])
def test_format_problem_is_found(problem)
def test_empty_file_range(): # 0-0 is a problem: ranges are 1 to 2000 characters
def test_time_bands(): assert [time_status(s, 300, 600) for s in (300, 301, 600, 601)] == [PASS, WARN, WARN, FAIL]
def test_search_time_is_scaled(): # 100 questions in 45 s -> 90 s per 200 -> PASS
def test_recall_bars(): # docs 0.79 fail, 0.80 warn, 0.83 pass; code 0.49 fail, 0.50 warn, 0.53 pass
def test_moulinette_decides(): # fake script printing "Recall@5: 0.700" -> FAIL even if ours is 0.85, plus WARN for the difference
def test_missing_datasets_skip(): assert verdict == INCOMPLETE
def test_slow_first_index_with_download_is_timed_again()
@pytest.mark.parametrize("variant", ["long_sources", "wrong_prefix"])
def test_variant_is_caught(variant)
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Check ids: `index.run`, `index.time`, `public.format`, `public.time`, `public.recall_docs`, `public.recall_code`, `public.evaluate`, `public.moulinette`. Both timed commands use `timed=True` and store the load average. For every missed question, one more search with `k=50` gives `details.misses[].reason`: `file_never_returned`, `wrong_part` or `ranked_low` with its rank. A downloaded model is noticed by growth of `HF_HOME`.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Check indexing and the public questions`. Send a screenshot.

### Task 9: Planted facts and the file map

**Files:**
- Create: `planting/facts.py`, `planting/templates.py`, `sections/planted.py`, `frontend/src/components/FileMap.tsx`
- Test: `tests/planting/test_facts.py`, `tests/sections/test_planted.py`, `frontend/tests/FileMap.test.tsx`

**Interfaces:**
- Consumes: `search_questions`, `rng_for`.
- Produces:

```python
class Fact(BaseModel):
    id: str; kind: Literal["docs", "code"]; name: str; value: str; sentence: str
    question: str; reworded: str
    file_path: str; first: int; last: int      # character range of the sentence
    many_bytes: bool
class Planting(BaseModel): facts: list[Fact]; files: dict[str, str]; decoys: list[str]
def allowed_folders(corpus: Path, answered: Sequence[Path]) -> dict[Literal["docs", "code"], list[str]]
def make_facts(corpus: Path, folders: ..., rng: random.Random) -> Planting   # 12 docs, 8 code
def is_hit(fact: Fact, sources: Sequence[Source], k: int = 5) -> bool
def planted(ctx) -> Iterator[CheckResult]
```

- `RunContext` gains `prepare_second_index() -> Planting`: writes facts (and, after Task 12, open data) and runs `index` once without cleaning. Quick mode, or a first index over 5 minutes, uses the slice.

- [ ] **Step 1: Write the failing tests**

```python
def test_counts(): assert (docs, code, many_bytes) == (12, 8, 1)
def test_same_seed_same_facts(); def test_other_seed_other_names()
def test_names_absent_from_corpus()
def test_range_is_exactly_the_sentence(): assert text[f.first:f.last] == f.sentence
def test_python_files_parse(): ast.parse(text)
def test_path_reveals_nothing(): # neither name nor value in the path
def test_decoys_never_contain_the_value()
def test_reworded_shares_only_the_name()          # no other content word
def test_only_folders_with_real_sources(): # a corpus with tests/ and .github/ gets nothing there
def test_half_covered_is_a_hit(): # 50 % yes, 49 % no, rank 6 no, right range in wrong file no
def test_selective_indexer_passes(): # fake project limited to docs/ and vllm/ -> exact passes
@pytest.mark.parametrize("variant", ["hardcoded_answers", "byte_offsets", "stale_index"])
def test_variant_is_caught(variant)
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** At least 10 sentence templates per kind, each with question, reworded question and a code form (constant, default argument, docstring). Names: 2 or 3 random syllables plus a noun. Check ids: `planted.exact` (fail below 0.80 docs or 0.50 code), `planted.reworded` (warn below 0.50), `planted.offsets` (fail if the many-byte file is returned, but every returned range is shifted off the fact by the extra bytes), `planted.single_search` (output names the file), `planted.stale` (slice check from Decisions). `details.facts[]` carries state, reason, returned sources and file lengths for the ball and the map.
- [ ] **Step 4: Implement `<FileMap>`**: one bar per returned file, ranges and fact by position; the fact's mark is at least 6 px wide and has a text label for screen readers.
- [ ] **Step 5:** Run all tests. Expected: PASS.
- [ ] **Step 6: Commit** `Plant unpredictable facts and show where results land`. Send screenshots of the live ball and one missed fact.

### Task 10: Edge cases

**Files:**
- Create: `sections/edge.py`
- Test: `tests/sections/test_edge.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class EdgeCase:
    id: str; title: str; quick: bool
    prepare: Callable[[RunContext], None]
    argv: Callable[[RunContext], list[str]]
    judge: Callable[[CommandResult, RunContext], str | None] = lambda r, c: None   # extra problem
def edge_cases() -> list[EdgeCase]
def edge(ctx) -> Iterator[CheckResult]
```

- [ ] **Step 1: Write the failing tests**

```python
def test_every_row_of_the_spec_has_a_case(): # targets: query, k, dataset, results, index, corpus, output, commands
def test_correct_project_passes_all()
def test_clean_error_passes(): # exit 1 with "Error: JSONDecodeError: line 1" -> PASS
def test_traceback_with_exit_zero_fails()
def test_cases_do_not_affect_each_other(): # index deleted in one case, next case still finds results
def test_permission_cases_skip_when_not_enforced(): # running with CAP_DAC_OVERRIDE -> SKIPPED, not mandatory
def test_chunk_size_unused(): # 2000 returns nothing over 500 characters -> FAIL
def test_each_index_file_is_corrupted_in_turn(): # at most 10 files, largest first
@pytest.mark.parametrize("variant", ["ignored_chunk_size", "traceback_on_bad_json", "k_zero_returns_sources"])
def test_variant_is_caught(variant)
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement** every row of the spec's section 6 on the slice, each inside `ws.index_copy()`. Limits: 60 s per search case, 120 s per index case. Values over the system's argument limit go through a dataset file instead of the command line. Quick keeps chunk size, empty query, `k` 0 and -1, missing and malformed dataset, no index, unknown command. Long input is shortened in `command` for display, with its length.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Try to crash the project with edge cases`. Send a screenshot of a failing case.

### Task 11: Fuzzing

**Files:**
- Create: `sections/fuzz.py`
- Test: `tests/sections/test_fuzz.py`

**Interfaces:**
- Produces: `fuzz_inputs(rng: random.Random) -> Iterator[FuzzInput]` (kind `argument`, `dataset` or `corpus`, with the exact content); `fuzz(ctx) -> Iterator[CheckResult]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_same_seed_same_inputs(): # first 50 equal
def test_budget_is_kept(): # 120 s budget, injected clock -> no input started after it
def test_failure_keeps_exact_input(): # replaying details.input reproduces the traceback
def test_equal_tracebacks_are_one_finding(): # grouped by last traceback line and location
def test_hang_is_a_failure(): # single input over 30 s
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Rotate the three kinds. Corpus inputs are put into one index run in batches of ten; when a batch fails, files are retried one by one to name the cause. Binary input is stored as base64 in `details`.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Fuzz commands, datasets and corpus files`. Send a screenshot.

### Task 12: Open data

**Files:**
- Create: `core/downloads.py`, `sections/open_data.py`
- Test: `tests/core/test_downloads.py`, `tests/sections/test_open_data.py`

**Interfaces:**
- Consumes: `prepare_second_index`, `search_questions`.
- Produces: `fetch(url: str, sha256: str, cache: Path) -> Path`; `OpenItem(question, file_path, first, last, answer, source)`; `pick_items(squad: Path, cosqa: Path, rng) -> tuple[dict[str, str], list[OpenItem]]`.

- [ ] **Step 1: Write the failing tests** with a few handwritten items in each set's format

```python
def test_ranges_match_text(): # SQuAD answer text; CoSQA function text
def test_wrong_hash_is_refused_and_removed()
def test_offline_skips_without_changing_verdict(): assert status == SKIPPED and not mandatory
def test_low_score_never_fails(): # recall 0.0 -> status PASS, score shown
def test_unparsable_functions_are_left_out(): # 2 of 500 are not valid Python 3
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Sources: `dev-v2.0.json` from `rajpurkar/SQuAD-explorer` and `cosqa-retrieval-dev-500.json` from `Jun-jie-Huang/CoCLR`, both through `raw.githubusercontent.com` at a full commit id with recorded SHA-256. The vLLM v0.10.1 fallback corpus uses `fetch` too. The start page credits both sets with their licenses.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Score retrieval on SQuAD and CoSQA`. Send a screenshot.

### Task 13: Answers

**Files:**
- Create: `core/grading.py`, `sections/answers.py`, `frontend/src/components/AnswerCard.tsx`
- Test: `tests/core/test_grading.py`, `tests/sections/test_answers.py`, `frontend/tests/AnswerCard.test.tsx`

**Interfaces:**
- Produces:

```python
class Grade(StrEnum): GOOD, WEAK, BAD
class AnswerGrade(BaseModel): grade: Grade; correct: bool | None; similarity: float | None; grounded: float; readable: bool; reason: str
def grade_answer(answer: str, sources_text: str, expected: str | None, reference: str | None, embed: Embedder | None) -> AnswerGrade
```

- Rules: unreadable is bad. Otherwise good needs correct (value contained, or similarity >= 0.70) and grounded >= 0.70; bad when wrong (similarity < 0.40, or value absent) and grounded < 0.40; everything else is weak. The three numbers are provisional until Task 19.

- [ ] **Step 1: Write the failing tests**

```python
def test_value_with_other_formatting(): # "4,817 seconds" matches 4817
def test_think_block_is_unreadable(); def test_repetition_is_unreadable(); def test_empty_is_unreadable()
def test_invented_names_lower_grounding()
def test_no_embedding_model_leaves_correct_unknown(): # correct is None, grade at most WEAK
def test_planted_counts(): # 0 of 4 FAIL, 1 WARN, 2 PASS
def test_only_retrieved_facts_are_asked(); def test_nothing_retrieved_skips()
def test_grades_are_manual_status()
def test_variant_is_caught("empty_answers")
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Embeddings use `fastembed` with `all-MiniLM-L6-v2`, stored under `/storage`, no torch in our image. Check ids: `answers.format`, `answers.single`, `answers.planted`, `answers.graded` (manual, 12 answers in `details`). `answer_dataset` gets 600 s. Each card shows question, answer, grade with reason, sources and reference.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Grade generated answers as guidance`. Send a screenshot.

### Task 14: Bonuses and the Try it button

**Files:**
- Create: `planting/semantic_pairs.py`, `sections/bonus.py`, `frontend/src/components/BonusForm.tsx`
- Modify: `core/context.py` (`BonusConfig` as in the spec's TOML), `api/routes.py`, `fixtures/student/src/concepts.json`
- Test: `tests/planting/test_semantic_pairs.py`, `tests/sections/test_bonus.py`, `frontend/tests/BonusForm.test.tsx`

**Interfaces:**
- Produces: `load_bonus(project: Path) -> BonusConfig` from `rag-tester.toml`; `semantic_facts(rng) -> list[Fact]` (8); `POST /api/try {bonus, form}` returning `202 {id}` for a queued job, with its result at `GET /api/try/{id}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_pairs_share_no_stem(): # every pair, checked by code
def test_semantic_needs_half_and_not_less_than_default()
def test_hybrid_needs_exact_bar_too()
def test_incremental(): # new found, edited found, deleted gone, faster; speed ignored if first index < 10 s
def test_cache_gain_under_ten_percent_is_manual()
def test_stale_query_cache_is_caught()
def test_http(): # starts, right file, one answer, broken JSON, empty query, k=0; server stopped afterwards
def test_http_never_ready_reports_output(): # 60 s limit
def test_empty_bonus_is_skipped(); def test_bonus_note_when_mandatory_failed()
def test_arguments_are_split_not_run_by_a_shell(): # "--method x; touch /tmp/a" creates nothing
def test_try_is_refused_during_a_run(): assert status_code == 409
def test_bad_toml_is_reported_on_the_page()
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** At least 16 handwritten pairs in 8 subjects far from vLLM, files under 800 characters. `{port}` is a free port. Edits for the incremental and caching checks are made in the slice. Every bonus result has `mandatory=False`. Fill `concepts.json` from the pairs so the fake project passes.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Check the five bonuses and let students try their commands`. Send a screenshot.

### Task 15: Quick and Full, time left, Continue

**Files:**
- Modify: `core/engine.py`, `core/context.py`, `store/repo.py`, `frontend/src/pages/{Start,Live}.tsx`
- Test: `tests/core/test_modes.py`, `tests/worker/test_continue.py`, `frontend/e2e/continue.spec.ts`

**Interfaces:**
- Produces: `plan_sections(mode, chosen) -> list[Section]` (adds what a section needs); `estimate_left(done, planned, mode) -> float`, from this project's last run in the same mode, else defaults in one table.

- [ ] **Step 1: Write the failing tests**

```python
def test_quick_sections(): assert plan_sections(QUICK, None) == [SETUP, INDEX, PUBLIC, PLANTED, EDGE]
def test_needed_sections_are_added(): assert plan_sections(FULL, [ANSWERS]) == [SETUP, INDEX, PLANTED, ANSWERS]
def test_whole_corpus_indexed_at_most_twice(): # counts index runs with the full data active
def test_slow_first_index_moves_second_to_slice()
def test_index_stops_after_ten_minutes()
def test_continue_keeps_seed_and_results(): # kill in EDGE -> only EDGE repeated; facts identical
def test_continue_after_goinfre_wipe(): # clone gone -> recreated; missing database -> clear message
def test_disk_full_interrupts_with_reason(): # OSError ENOSPC -> INTERRUPTED, reason names free space
def test_new_commit_since_interruption(): # Continue is refused with "project changed, start again"
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** Continuing recreates the clone at the saved commit and rebuilds the index without judging it again.
- [ ] **Step 4:** Run all tests. Expected: PASS.
- [ ] **Step 5: Commit** `Add quick and full modes and continuing after a logout`. Send a screenshot of an interrupted run with **Continue**.

### Task 16: History, comparison, upload and saved reports

**Files:**
- Create: `api/uploads.py`, `store/reports.py`, `frontend/src/pages/{History,Compare}.tsx`, `frontend/src/components/DataFiles.tsx`
- Test: `tests/api/test_uploads.py`, `tests/store/test_reports.py`, `frontend/e2e/history.spec.ts`

**Interfaces:**
- Produces: `PUT /api/data/{slot}` (slots are the fields of `DataFiles`; the corpus as `.zip` or `.tar.gz`); `GET /api/compare?a=&b=`; `save_report(run, folder)`, `load_reports(folder, repo)`, file name `<date>-<seed>-<id>.json`.

- [ ] **Step 1: Write the failing tests**

```python
def test_archive_cannot_escape(): # ../ and absolute paths and links pointing outside are refused
def test_dataset_is_validated_on_upload(): # wrong shape -> 422 with the reason
def test_size_limit(): # 1 GB, streamed to disk
def test_reports_load_after_database_loss()
def test_broken_report_file_is_ignored_with_a_warning()
def test_report_contains_no_home_path()
def test_compare_lists_changed_checks(): # fixed, newly failing, unchanged count
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5: Commit** `Keep, compare and restore past runs`. Send screenshots.

### Task 17: Glossary and skills

**Files:**
- Create: `GLOSSARY.md`, `.agents/skills/{tdd,diagnosing-bugs,codebase-design,domain-modeling,writing-for-agents}/` with the MIT notice and source commit, `.agents/skills/{add-check,run-rehearsal}/SKILL.md`, `.claude/skills` (link to `.agents/skills`), `scripts/check_skills.py`
- Modify: `AGENTS.md`

- [ ] **Step 1: Write `check_skills.py`**, run in CI: every skill has `name` and `description`, every relative link exists, every copied skill names its source commit. Run it. Expected: FAIL.
- [ ] **Step 2:** Copy the five skills unchanged from `mattpocock/skills` at `688f28b`. Read each one first; leave out hooks and scripts that run by themselves.
- [ ] **Step 3:** Write `add-check` (failing variant first, then the check, then its text on the page) and `run-rehearsal` (start, wait, read the report, take a screenshot). Follow `add-check` once for a trial check to prove it works, then discard the trial.
- [ ] **Step 4:** Run `check_skills.py`. Expected: PASS.
- [ ] **Step 5: Commit** `Add the glossary and agent skills`.

### Task 18: Self-test, security and release workflows

**Files:**
- Create: `.github/workflows/{self-test,full-rehearsal,release,security}.yml`, `.github/dependabot.yml`, issue forms, pull request template, `CONTRIBUTING.md`, `CHANGELOG.md`, `backend/tests/test_self_test.py`

- [ ] **Step 1: Write the failing self-test**

```python
def test_correct_project_is_ready(): assert full_run(None).verdict == READY
@pytest.mark.parametrize("v", variant_names())
def test_variant_caught_by_its_check(v):
    check, status = expected_failure(v)
    assert full_run(v).status_of(check) == status
    assert failures(full_run(v)) <= related_checks(v)     # listed in variants.toml, no unrelated failure
def test_ready_with_ten_seeds(): # ten seeds on the correct project, all READY
```

- [ ] **Step 2:** Run it, and fix whatever it uncovers in the owning section with a test there.
- [ ] **Step 3: Write the workflows** as in the spec's table. `self-test` runs variants as a matrix through the page in the Compose stack. `full-rehearsal` is weekly and manual, without 42's files. Actions are pinned to commit ids; only `release` may write packages and contents.
- [ ] **Step 4:** Push and look at every workflow run. Expected: green. A red run is fixed, never skipped.
- [ ] **Step 5: Commit** `Test the tester on every push and automate releases`. Send a screenshot of the workflow runs.

### Task 19: The real rehearsal and calibration

**Needs from the owner:** 42's corpus, datasets and moulinette. **Needs in this environment:** hosts `huggingface.co` and `download.pytorch.org`, requested with `update_environment` at this point.

- [ ] **Step 1:** Run Full on `jasuoh/42-RAG-against-the-machine` (read-only) with the real data, with five seeds. Record times, recall, planted, semantic and answer scores.
- [ ] **Step 2:** Compare our recall with the moulinette's. Expected: equal to three decimals; otherwise fix `recall.py` with a test that shows the difference.
- [ ] **Step 3:** Read all graded answers by hand and adjust the provisional numbers (reworded 0.50, semantic half, answers 0.70 and 0.40). Write the values and the evidence into the spec.
- [ ] **Step 4:** For every reported failure, decide with evidence whether the project or the tester is wrong. Fix tester mistakes with a test; report project problems to the owner without changing that repo.
- [ ] **Step 5:** Check the time targets: Quick about 10 minutes, Full under 35. If missed, reduce case counts and record it.
- [ ] **Step 6: Commit** `Calibrate on a real project`. Send screenshots of the full report.

### Task 20: Release preparation

- [ ] **Step 1:** Finish `README.md`: what it is, `make run PROJECT=...`, a real screenshot, a sample report, how grading works, badges, licenses of fonts, skills and open data.
- [ ] **Step 2:** Search the whole history for 42's files, secrets, private e-mail addresses and home paths. Expected: none. Report the result to the owner.
- [ ] **Step 3:** Owner's checks on a campus PC: `make run`, Docker folder message, free space, smooth page, one Quick run, logout and **Continue**. Fix what fails.
- [ ] **Step 4:** Owner tries it on two or three other students' projects, with their agreement. A different but correct design that fails is a tester bug.
- [ ] **Step 5:** Ask the owner before tagging `v1.0.0`. The owner switches the repo to public and turns on branch protection.
