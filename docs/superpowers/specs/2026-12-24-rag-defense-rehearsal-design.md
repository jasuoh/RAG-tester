# RAG defense rehearsal: design

Status: approved by the owner on 2026-12-24. Will be built as one version.
Items marked **(call)** were settled while writing and were not discussed.

## Intent

A tester for the 42 project "RAG against the machine" (subject v2.0). A student
starts a rehearsal in the browser before the defense and learns whether the project would hold up.
It must show that a project *actually works*, so part of every run is invented on
the spot and cannot be predicted, hardcoded or tuned for.

**Goals**
- Rehearse the automated defense flow with the subject's literal commands.
- Check the mandatory part and the five bonuses.
- Prove retrieval and answering on facts that did not exist before the run.
- Give each failure a subject reference, the exact command and its output.

**Non-goals**
- Failing a project over answer style. Answers get a grade as guidance.
- Improving the project's recall.
- Preparing the student for oral defense questions.
- Shipping 42's datasets, corpus or moulinette. The student supplies them.

**Anti-goals** (failures even if it runs)
- Failing a correct project over something the subject leaves open.
- Passing a project that hardcodes, caches stale results or fakes offsets.
- Changing anything in the student's own folder.

## Approaches

| Approach | Trade-off |
|---|---|
| **Planted facts (chosen)** | Correct answer always known; only a working pipeline finds it. Invented names are easy for BM25, so a reworded level is added. |
| Questions from real vLLM docstrings | More realistic, but vague or multi-answer questions mean a miss proves nothing. |
| Questions written by an AI model | Most natural, but needs a key or big download and may have wrong answers. |

Chosen by the project owner: planted facts only. Real-code questions are not built.

| Interface | Trade-off |
|---|---|
| **Local web UI in Docker, no CLI (chosen)** | Best for exploring results, isolates student code, same setup everywhere. Needs Docker; first start is a big download. |
| Terminal only | Least work, but failures and answers are awkward to read. |
| Hosted website | No install, but runs strangers' code on a server and its timings say nothing about a campus machine. |

## Constraints

- Black box: use the project only through its commands, files and HTTP port;
  never import its code.
- The subject does not define what `search` and `answer` print. Ranking is
  therefore judged only on files written by `search_dataset` / `answer_dataset`.
  Single commands must merely run cleanly; `search` must also print the expected
  file path somewhere.

## Use

`make run PROJECT=~/rag`, then open `http://localhost:4242`. The
Makefile is the only terminal step; it wraps Docker Compose and remembers the
folder in `.env`. The project is mounted read-only.

The tester does everything else itself inside the worker: installing, indexing,
searching, answering and grading. Students only watch and read results in the
page. Their own index and outputs are never used or touched.

**Where 42's files come from.** The corpus (`vllm-0.10.1`), the four public
dataset files and the moulinette are looked for by name at any depth:

1. in the tested project's working folder, including git-ignored `data/`;
2. in an optional second folder, `DATA=~/rag-data`;
3. otherwise the page lists what is missing and lets the student upload it.

`data/` is often a link to goinfre, and a container cannot follow a link that
leaves the mounted folder. `make run` therefore finds such links and mounts their
targets read-only as well; a broken link is reported on the page. **(call)** Links
that are part of the repository, or lead to the home folder or a hidden folder, are
not followed: somebody else's project must not choose what it can read.

Without the corpus, vLLM v0.10.1 is downloaded from GitHub so planted, open-data,
fuzz and edge checks still run. Checks needing the public datasets are then
skipped and the verdict is `INCOMPLETE`.

| Page | What you do there |
|---|---|
| New rehearsal | Pick a project and sections, fill in bonus commands, optionally enter a seed, start |
| Live run | Watch each check finish and read its output; cancel |
| Report | Verdict, each failure's details, planted facts with the file map, graded answers to read |
| History | Past runs; compare two runs of one project |

- Two modes, Quick and Full (below). Sections can also be picked one by one; what
  they need, such as an index, runs too.
- The seed is shown in every report; entering it replays the same planted facts.
- One rehearsal runs at a time, so timings are not disturbed.

## Quick and Full, and the 42-minute logout

42 PCs log a user out after 42 minutes, which may also stop Docker. Time targets
are estimates until measured on a campus PC.

| | Quick, about 10 minutes | Full, under 35 minutes |
|---|---|---|
| Setup, index, public questions | yes | yes |
| Planted facts | in a small slice of the corpus | in the whole corpus |
| Edge cases | chunk size and the most common crashes | all |
| Answers, fuzzing, open data, bonuses | no | yes |

- The whole corpus is indexed at most twice in a Full run: once untouched, once
  with planted and open data added together. Everything else uses the small slice.
- Indexing is stopped after 10 minutes. If the first
  index was slower than 5 minutes, the second one uses the small slice too.
- Mandatory sections run first, bonuses last.
- Every finished check is saved at once. After a logout or restart the run shows
  as interrupted, keeps its results and offers **Continue**, which repeats only the
  unfinished section and what it needs, with the same seed.
- The page shows the time used and the estimated time left.

## Look

Chosen by the owner from several rounds of mockups and later of real screenshots: clean,
calm, rounded, a glass effect and not too much of anything. `2026-12-24-look-mockup.html`
in this folder only shows the first idea.

- **Colors:** midnight cyan in the dark, porcelain with cobalt in the light, each with one
  accent for the main button and for what is chosen. Green, amber and red are used only for
  found or passed, waiting or warning, and missed or failed, always with an icon or word. A passed
  check is only a fine green tick; what needs a look has a filled icon.
- **Background:** soft liquid metal that flows slowly and bends a little around the mouse. It
  stands still while speed is measured and on a PC without a graphics card. Away from the
  live page it rests during the whole rehearsal.
- **Chrome:** only the one headline of a page looks like metal.
- **Bars and checkboxes:** thick and round like glass tubes, in the accent color, with a small
  line at the limit. The icon next to a bar says whether it passed.
- **Looks:** the page follows the PC's dark or light setting. The settings also offer
  Graphite, Silver and Violet. None uses green, amber or red as its accent, because
  those mean a result.
- **Glass:** see-through panels with a thin edge and round corners.
- **Font:** Inter, with JetBrains Mono for commands. Both are served by the
  app itself, so the page loads nothing from other sites.
- **Space:** pages use the whole width of a large screen, up to 1880 px. The five numbers
  a defense is about are shown large, each with a mark at its limit.
- **Only what matters first:** the start page shows the mode and the button. Sections,
  bonuses, seed and the state of the PC are folded away, each with a short note, and
  the PC unfolds by itself when something is missing. A report lists what needs a look and
  puts details beside it; passed checks come with a click. The live page shows the
  command, and its output on request.
- **Bar:** stays at the top. In a report it shows the verdict and the five numbers once
  they are scrolled away, and the list of sections stays beside the checks.
- **Live page:** a click on a section shows what it has found so far.
- **History and comparison:** the five main numbers per run, a small curve for each once
  a project has two finished runs, and bars for before and after. An arrow and a word say
  better, worse or same; times within 10 % count as the same.
- **Drop:** a slowly turning drop of liquid metal. Its 20 glass beads are the planted
  facts and change color when found or missed, and every finished check sends a wave
  through it. It is large on the start and live pages, and next to the verdict. A browser
  without WebGL shows a ball of dots instead.
- **Panels:** headline, main button and drop stand directly on the background; only lists
  and numbers sit in glass. The main button is polished metal.
- **Mouse:** the glass edges near the mouse shine a little, and it tilts the drop. All of
  it rests while speed is measured.
- **Speed:** the page runs on the PC being timed. The drop stands still while index
  or search time is measured, when the tab is hidden, and when the system asks for
  reduced motion. A switch turns all effects off. Nothing blurs its background, and the
  metal rests while the page scrolls, so that scrolling stays smooth on a slow PC.
- Text has a contrast of at least 4.5:1; some amber text in the light mockup still
  has to be darkened. Pages also work at phone width.
- The drop is our own WebGL code and the ball plain canvas code, without a 3D or animation library. **(call)**

## Tech stack

The project runs in Docker with a web UI. Decided by the owner.

| Service | Built with | Job |
|---|---|---|
| `app` | FastAPI; serves the built React page | API, live progress over server-sent events |
| `worker` | Python, `uv`, `pydantic` | Runs the rehearsal and the student's project |

- Page: React, TypeScript, Vite, Tailwind, TanStack Query. Its API types are
  generated from the server's OpenAPI schema.
- SQLite (SQLAlchemy, Alembic) stores runs, results and the job queue in one file
  that both containers open. No database container, no Redis.
- The worker has `git`, `make` and `uv`, is based on Ubuntu so the Ubuntu
  moulinette runs.
- Under rootless Docker the containers run as their own root, which is just the
  student's normal account outside; any other user could not write to the mounted
  folders. Under normal Docker they run with the student's user id. All extra
  privileges are dropped in both cases.
- The host's Docker socket is never mounted: it would give student code control
  of the whole machine. **(call)**
- Only `app` is published, on 127.0.0.1. Caches live in goinfre (below).
- Checks are a plain Python library with no web or database code, so tests can
  call them directly.

## Storage on 42 machines

The tester runs on 42 PCs, where the home folder is small. The owner asked for a
Makefile that uses goinfre; the details are proposals. Everything large goes to
goinfre, the machine's big local disk.

- Location: `STORAGE_DIR` if set, else `/goinfre/$USER`, else `~/goinfre`, each with a
  folder `ragvex-storage` of our own, because `make clean` deletes in there. Without
  goinfre, as on a Mac, it is `storage/` in the repo folder (git-ignored).
- The package cache, model cache, temporary clones and database are folders in
  there, not Docker volumes. Package cache and clones share one disk, so `uv` can
  link packages instead of copying them.
- 42 PCs use rootless Docker, and its image folder is probably already on goinfre
  (not confirmed by the owner). Nothing depends on that guess: `make run` asks
  Docker for the folder and checks where it is and how much space is free.
  If the folder turns out to be in the home folder, it stops and explains how to
  move it; it never changes Docker's settings itself.
- With rootless Docker, files a container writes can belong to a user id the
  student cannot delete directly, so `clean` and `fclean` delete them through a
  container.
- If the storage disappears during a run, the page says so and `make run` repairs it.
- goinfre belongs to one machine and may be wiped. Finished reports are therefore
  also written as small JSON files to `reports/` in the repo folder (git-ignored)
  and loaded again on start. Models and packages simply download again.
- Our images contain no torch or models. Each clone is deleted after its run.
- A rehearsal does not start when free space is below what it needs; the page
  says how much is missing.

| Make target | Does |
|---|---|
| `make run` | Check storage, start everything, print the address |
| `make stop` | Stop everything; nothing is lost |
| `make clean` | Stop and delete temporary clones |
| `make fclean` | Also delete caches, database and this project's images, after asking; reports stay |
| `make re` | `fclean`, then `run` |

Contributors also get `make lint` and `make test`.

## Verdicts

- **pass**, **fail** (breaks the subject), **warn** (suspicious or a heuristic),
  **manual** (student must look), **skipped** (missing input).
- Overall verdict: `READY`, `NOT READY`, or `INCOMPLETE` if a mandatory check was
  skipped, for example because datasets are missing.
- Bonus results are always shown. If the mandatory part fails they carry the
  note "would not be graded yet", as in subject chapter IX.

### How strict

| Result | What leads to it |
|---|---|
| Fail | Traceback, crash or hang; wrong JSON format; source over 2000 characters; `--max_chunk_size` without effect; recall below the bar; `uv sync` or lint fails; required file or Makefile rule missing; a required pydantic model missing; no Python Fire |
| Warning | Recall less than 0.03 above the bar; time limits exceeded moderately (below); BM25 or TF-IDF, a progress bar or docstrings not found; a README point of chapter VIII missing |
| Own judgement | Answer quality; whether Python and Markdown use two different chunking strategies |
| Not checked | Chunker design, extra commands, extra models |

**Time depends on the PC, so time limits are lenient:**

| | Pass | Warning | Fail |
|---|---|---|---|
| Index | up to 5 min | 5 to 10 min | over 10 min, stopped |
| Search, 200 questions | up to 90 s | 90 to 180 s | over 180 s |

The warning names the subject's limit and shows how busy the PC was.

**Pydantic models.** The source is read, not imported. Each of the subject's eight
models must exist by name somewhere under `src/`, derive from `BaseModel` directly
or through another model, and have the subject's fields: `MinimalSource`,
`UnansweredQuestion`, `AnsweredQuestion`, `RagDataset`, `MinimalSearchResults`,
`MinimalAnswer`, `StudentSearchResults`, `StudentSearchResultsAndAnswer`. Extra
fields and models are fine, since the subject allows them.

## The run

### 1. Setup
- Clone the last commit to a temporary folder inside the worker; warn about uncommitted changes.
- Copy the corpus to `data/raw/` and datasets to
  `data/datasets/{Unanswered,Answered}Questions/`.
- Run every command from the clone's root with a time limit, and kill its whole
  process group on timeout. Remove the tester's own virtualenv variables.
- Point `UV_CACHE_DIR` and `HF_HOME` at a cache shared between runs, so models
  and torch are not downloaded each time. **(call)**
- Fail: missing `src/`, `pyproject.toml`, `uv.lock`, `README.md`, Makefile or one
  of its rules (`install run debug clean lint`); failing `uv sync` or `make lint`;
  wrong README first line; the project calling the moulinette.
- Warn: `make lint` does not run flake8, mypy or one of the subject's mypy options,
  which may also stand in mypy's settings.
- Warn: no sign of BM25 or TF-IDF in the code or dependencies (the subject demands
  at least one, but a self-written version may be hard to recognise); no use of `tqdm` found; `Qwen/Qwen3-0.6B` not mentioned; large data files committed.
- Warn about each missing README point of chapter VIII: a section that is missing or
  empty, no references, no word on how AI was used, no recall numbers, not in
  English. Only the first line fails, because it can be checked exactly.

### 2. Index
- Run `index --max_chunk_size 2000` on the untouched corpus from a clean state.
  Pass, warn or fail by the time table above.
- If it was stopped at the limit *and* models were downloaded meanwhile, clean and try
  once more. Otherwise the report only mentions the download: a second index costs
  minutes and could at most turn a warning into a pass.
- The report says timings depend on the machine.

### 3. Search
- `search_dataset --k 10` on public docs and code questions, into output folders
  scoped as in the subject. The questions were never searched on this index, so
  a query cache cannot help. Judge the time by the table above, scaled to 200 questions.
- Validate output: schema; every id once and question text unchanged; correct
  `k`; at most `k` sources; existing corpus paths, verbatim; ranges inside the
  file and 1 to 2000 characters long.
- Recall@1/3/5/10 with IoU >= 0.05. Fail below 0.80 docs or 0.50 code at 5.
- Run the project's own `evaluate` on the same files. It must run cleanly; if its
  recall@5 can be read from the output and differs from ours, that is a warning.
- If the moulinette is present, run it with the subject's arguments. It decides;
  a difference from our figure is a warning.

### 4. Planted facts
Each run plants 20 facts, 12 in Markdown and 8 in valid Python files, in random
corpus folders that hold sources of the public questions, or else under `docs/`
and `vllm/`. The subject lets a project index only the files it judges useful, so
a fact in, say, a test folder would fail a correct project. **(call)**

- Names are made of random syllables and checked to be absent from the corpus.
  Values are random too.
- File names are neutral (`notes_83f1.md`): a path must not give the answer away.
- Files are about 6000 characters of filler taken from real corpus files, with
  the fact at a random position, so finding the file is not enough.
- Decoys: other files mention the same name without the value, or state the same
  kind of fact for another name.
- One Markdown file has over 2000 extra UTF-8 bytes before the fact, so byte
  offsets instead of character offsets miss it. It is reported separately.
- Questions go into a dataset with a random file name, random ids and a save
  folder containing a space.

Run `index` again *without* cleaning, then `search_dataset`.

- **A hit** is a top-5 result in the right file covering at least half of the
  fact sentence. IoU is not used here: a one-line fact inside a correct
  2000-character chunk would score below 0.05.
- **Exact level** (question uses the invented name): fail below the subject's own
  0.80 docs / 0.50 code.
- **Reworded level** (same facts, name kept, everything else paraphrased): below
  0.50 is a warning, as the subject sets no bar for it.
- If the facts are missing, clean and index once more, on the small slice to save
  time. If they then appear, the cause is a stale index: a warning here, and a fail for the incremental bonus.

### 5. Answers
- `answer_dataset` on 4 planted questions whose fact was retrieved, using the
  project's own search results. Validate the output format.
- Count answers containing the planted value. Fail at 0 of 4; warn at 1; pass
  from 2, given the subject's tolerance for the small model. **(call)**
- Also answer 4 public and 4 open-data questions, then grade all 12:

| Part of the grade | How it is measured |
|---|---|
| Correct | Contains the planted value or open-data answer; for public questions, closeness in meaning to 42's reference answer, using a small local embedding model |
| Grounded | Share of names, numbers and file paths in the answer that appear in the retrieved sources |
| Readable | Not empty, repeating, cut off or containing leftover `<think>` text |

- Each answer is shown as good, weak or bad with the reason, next to its sources
  and the reference answer. No outside AI service or extra language model judges
  it. The grade is guidance: only the 0-of-4 rule above can fail a project.

### 6. Edge cases
The subject says the CLI must never crash with an unhandled traceback, so this
section tries hard to cause one. Cases that index use a small slice of the
corpus, to keep them fast.

**Chunk size really works.** Index with 200, 500, 1000 and 2000, search 20
questions each time, and measure the returned ranges:

- fail if any range is longer than the size asked for;
- fail if 2000 gives no range longer than 500: the option is being ignored;
- 0, -1, `abc`, 1.5 and 5000 must not crash, and never lead to a source over
  2000 characters. Size 1 must not crash or hang.

**Attempts to crash it**

| Target | Cases |
|---|---|
| Query | empty, spaces, newlines, nonsense, emoji, right-to-left text, only digits, only punctuation, 4000 characters, 100,000 characters, text Fire parses as a list, dict, `None`, `True` or a flag |
| `k` | 0, -1, `abc`, 1.5, `None`, 1000000, missing value |
| Dataset file | missing, a folder, empty file, malformed JSON, wrong shape, empty list, duplicate ids, empty question, no read permission, not UTF-8 |
| Results file for `answer_dataset`, `evaluate` | all of the above, plus sources naming a missing file, reversed ranges and ranges past the end of the file |
| Index | never built, deleted, each file in turn emptied or filled with garbage, interrupted halfway and then used |
| Corpus | missing, empty folder, only unsupported files, unreadable file, broken link |
| Output | save folder is a file, or cannot be written |
| Commands | unknown command, unknown option, required option missing |

A clean error and a sensible empty result both pass. Fail only on a traceback, a
crash by signal, a timeout, or sources returned for `k=0`. An error message that
merely names the exception type, without a traceback, passes. A traceback
for 100,000 characters is only a warning, because Python Fire itself crashes there, and
the subject requires Fire. Every case runs on
its own copy of the index, so one case cannot spoil the next.

### 7. Fuzzing
Random hostile input, generated from the run's seed within a two-minute budget:

- command values: random text, symbols, very long queries, odd numbers and paths;
- datasets: valid JSON with random fields removed, retyped, duplicated or cut off;
- corpus files: empty, binary, broken UTF-8, invalid Python, one huge line,
  Windows line endings, unusual file names.

A traceback, crash or hang fails, as in edge cases. The exact input is kept in the
report so it can be repeated.

### 8. Open data
Human-written questions show quality beyond planted facts and 42's public set.
Both sources were checked while designing:

| Set | Used as | License |
|---|---|---|
| SQuAD 2.0 | 5 random Wikipedia articles out of 35 as Markdown, 50 questions; exact answer positions are included | CC BY-SA 4.0 |
| CoSQA | 500 Python functions with real web search queries, grouped into `.py` files, 50 questions | C-UDA |

- They are added to the corpus together with the planted files, after the public
  questions were scored.
- A hit is a top-5 result containing the answer (SQuAD) or at least half of the
  function (CoSQA).
- The result is a quality score, never a failure: the subject promises nothing
  about this data, and other functions can also answer a CoSQA query.
- Files are downloaded on first use from a pinned version, not stored in our repo.
  The page credits both sets.

### 9. Bonuses
The subject names no bonus commands, so the student enters theirs on the New
rehearsal page. An optional `ragvex.toml` in the project's working folder
prefills the form and need not be committed. Bonuses left empty are skipped and do
not affect the verdict.

Semantic, hybrid and HTTP API each have a **Try it** button. It runs that command
once on the small slice of the corpus and shows the output, so a typo is found
before a long run. The first try has to install the project and takes longer.

```toml
[bonus]
index_args = ""                    # if bonuses need a different index

[bonus.semantic]
search_args = "--method semantic"
[bonus.hybrid]
search_args = "--method hybrid"
[bonus.incremental]
enabled = true
[bonus.caching]
enabled = true
[bonus.http]
command = "serve --port {port}"
search_path = "/search"
answer_path = "/answer"
query_field = "query"
k_field = "k"
```

| Bonus | Pass |
|---|---|
| Semantic | Finds at least half of 8 facts at k=10 when question and fact share no content word, and at least as many as default search |
| Hybrid | Meets the exact-level bar *and* finds at least as many of those 8 as default search |
| Incremental | After editing, adding and deleting one file each: new facts found, old ones gone, and faster than the first index |
| Caching | Repeated query returns identical results, and never the old result after its file changes |
| HTTP API | Starts, returns the right file for a planted question, answers one, and survives broken JSON, an empty query and `k=0` |

- Semantic facts come from handwritten sentence/question pairs on subjects far
  from vLLM (a lighthouse, a bakery) with random details. Otherwise real vLLM
  pages would be equally valid matches. Files stay under 800 characters since
  MiniLM reads only the start of a text. Code verifies no word stem is shared.
- Incremental speed is only judged if the first index took over 10 seconds.
- A made-up fact the search misses anyway never counts against incremental indexing,
  the cache or the API. If too few are found to judge, the student is asked to show it.
- Cache speed: compare a first query with the median of three repeats, after
  warming up with another query. Under 10 % gain is **manual**, not a failure:
  start-up time can hide a real cache.

## Report

The verdict with its failures and warnings on top, sections on the left, and the
chosen section's checks and their details on the right, as in the mockup. Each failure shows the subject
reference, expected, found, the project's exact command and its full output. For
a planted fact, a map shows each returned file as a bar, with the fact and the
returned ranges marked.

Every missed question, planted or public, names its reason, found by searching
once more with `k=50`: file never returned; right file, wrong part; or right
place, but ranked too low (with its rank).

## Testing the tester

- A tiny correct fake project and mini corpus must come out `READY`.
- Broken variants must each be caught by the intended check: byte offsets,
  hardcoded public answers, sources over 2000 characters, an
  ignored `--max_chunk_size`, a traceback on bad
  JSON, a stale index, a stale query cache, a missing Makefile rule.
- Playwright drives the real page against these fake projects.
- The owner reviews by outcome: every finished step is delivered with a screenshot
  of the real running tool and the test results. Mockups do not count.
- Before release, try it on two or three other students' projects, so that a
  different but correct design is not failed.
- Finally, run it on `jasuoh/42-RAG-against-the-machine` with the real data. The
  thresholds were checked there, see below.

**Calibration, 2026-12-24.** Three Full runs with 42's data, seeds 619321,
80440 and 397554, the last with all bonuses:

| Measured | Values | Decision |
|---|---|---|
| Recall@5 docs, code | 0.830, 0.576 | Equal to the moulinette to three decimals |
| Planted, exact (seeds 80440, 397554) | 19 of 19, 20 of 20 | Bars stay |
| Planted, reworded | 7, 10 and 13 of 20 | 0.50 stays, it only warns |
| Planted answers | 3, 4 and 4 of 4 | Pass from 2 stays |
| Graded answers | 12 read by hand | 0.70 and 0.40 stay. Another number than the reference is now wrong, and other words on open data are no longer |
| Semantic half | 8 of 8, default search 0 | 0.50 stays |
| Hybrid | 7 of 11 docs, 8 of 8 code | 0.80 stays: the default search of the same project finds all of them, and a bonus never changes the verdict |
| Full | 24 and 30 min on 4 slow cores, 8 of them for a second index that is gone now | Under 35 |

## Repository and CI/CD

Requested by the project owner; the details are proposals. Everything lives in
`jasuoh/Ragvex`.

A failed run sends the owner an email, so workflows start only when they are useful, and
everything can run locally first.

| Workflow | When | What |
|---|---|---|
| Checks | pushes that change more than documents, and pull requests | `scripts/check.sh` and browser tests; `scripts/self_test.sh`, where every broken variant must be caught; `make run` on the correct fake project, rehearsed through the page |
| Full rehearsal | by hand | A Full run on a public project and the real vLLM v0.10.1 source, without 42's files |
| Release | version tag | All checks, then a release with the notes from the changelog. No image is published, because `make run` always builds its own |
| Security | pull requests and weekly | CodeQL. Dependabot suggests updates once a month, in one pull request per group |

- 42's datasets and moulinette are never committed to our repo or used in CI.
- Workflows get read-only permissions, except the release job.
- Also: README with badges and a sample report, issue forms, a pull request
  template, a contributing guide, a changelog and the MIT license.
- The repo becomes public at the first release (owner's decision; the owner
  switches it). Before that, the whole history is checked for 42's files,
  secrets and private data. Copied skills and fonts keep their own licenses.
- Branch protection is a repository setting the owner has to switch on.

## Working agreements and agent setup

Decided by the project owner:
- Push only to `jasuoh/Ragvex`. Every other repository, including the RAG
  project under test, is read-only.
- Commits carry only the owner's git identity: no co-author or tool lines.
- The repo has an agent guide and uses skills such as Matt Pocock's.

Proposed details:
- `AGENTS.md` is the single guide (the plural is the name most tools look for):
  commands, layout, the rules above, test-first, never import student code, never
  commit 42's files. `CLAUDE.md` only points to it.
- `GLOSSARY.md` fixes the project's words: planted fact, decoy, hit, verdict.
- Skills copied from `mattpocock/skills` (MIT), pinned to one commit so every
  contributor has the same version, with the license notice kept: `tdd`,
  `diagnosing-bugs`, `codebase-design`, `domain-modeling`, `writing-for-agents`.
- Two skills of our own: `add-check` (add a check together with a broken fake
  project that proves it works) and `run-rehearsal` (run it and read the report).

## Known limits

- Student code runs inside the worker container. That protects the host's files,
  but the container still has internet access.
- Docker on macOS and Windows runs in a virtual machine, so timings are slower
  than on a Linux campus machine; the report says so. Memory of 6 GB or more is
  advised for the model.
- A full run takes minutes and several GB of disk for torch and the models.
- Rootless Docker on 42 PCs is reported by the owner; the image folder and free
  space still need a check on a campus PC.
- Real attachments are still to be supplied. Everything before the final run can
  be built with the mini corpus.

## Left to the builder

Module layout, templates and sentence pairs, log format, wording and time limits
for commands without one in the subject.
