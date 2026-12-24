# RAG defense rehearsal: design

Status: draft. Interface and tech stack are still being decided.
Items marked **(call)** were settled while writing and were not discussed.

## Intent

A tester for the 42 project "RAG against the machine" (subject v2.0). A student
runs one command before the defense and learns whether the project would hold up.
It must show that a project *actually works*, so part of every run is invented on
the spot and cannot be predicted, hardcoded or tuned for.

**Goals**
- Rehearse the automated defense flow with the subject's literal commands.
- Check the mandatory part and the five bonuses.
- Prove retrieval and answering on facts that did not exist before the run.
- Give each failure a subject reference, the exact command and its output.

**Non-goals**
- Grading answer style. The student judges that by eye.
- Improving the project's recall, or explaining each missed question.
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

## Constraints

- Black box: use the project only through its commands, files and HTTP port;
  never import its code.
- Python 3.10+, `uv`, `pydantic` for file formats, `rich` for output. **(call)**
- The subject does not define what `search` and `answer` print. Ranking is
  therefore judged only on files written by `search_dataset` / `answer_dataset`.
  Single commands must merely run cleanly; `search` must also print the expected
  file path somewhere.

## Use

```
uv run rag-tester <project> --data <attachments>
    [--only setup,index,search,planted,answers,edge,bonus]
    [--seed N] [--config FILE] [--keep]
```

- `--data`: the folder of subject attachments. The corpus (`vllm-0.10.1`), the
  four public dataset files and the moulinette are found by name at any depth,
  because attachment layouts differ. **(call)**
- `--only`: runs the named sections plus whatever they need (e.g. an index).
- `--seed`: replays the planted facts. The seed is printed in every report.
- `--keep`: keeps the temporary copy. Logs are always kept.
- Exit code 0 when ready, 1 when there is a failure or an incomplete check.

## Verdicts

- **pass**, **fail** (breaks the subject), **warn** (suspicious or a heuristic),
  **manual** (student must look), **skipped** (missing input).
- Final line: `READY`, `NOT READY`, or `INCOMPLETE` if a mandatory check was
  skipped, for example because datasets are missing.
- Bonus results are always shown. If the mandatory part fails they carry the
  note "would not be graded yet", as in subject chapter IX.

## The run

### 1. Setup
- Clone the last commit to a temporary folder; warn about uncommitted changes.
- Copy the corpus to `data/raw/` and datasets to
  `data/datasets/{Unanswered,Answered}Questions/`.
- Run every command from the clone's root with a time limit, and kill its whole
  process group on timeout. Remove the tester's own virtualenv variables.
- Point `UV_CACHE_DIR` and `HF_HOME` at a cache shared between runs, so models
  and torch are not downloaded each time. **(call)**
- Fail: missing `src/`, `pyproject.toml`, `uv.lock`, `README.md`, Makefile or one
  of its rules (`install run debug clean lint`); failing `uv sync` or `make lint`;
  wrong README first line; the project calling the moulinette.
- Warn: README sections not recognised; `fire`, `tqdm` or `pydantic` not among
  dependencies; `Qwen/Qwen3-0.6B` not mentioned; large data files committed.

### 2. Index
- Run `index --max_chunk_size 2000` on the untouched corpus from a clean state.
  Fail above 5 minutes.
- If it is too slow *and* models were downloaded meanwhile, clean and time again.
- The report says timings depend on the machine.

### 3. Search
- `search_dataset --k 10` on public docs and code questions, into output folders
  scoped as in the subject. The questions were never searched on this index, so
  a query cache cannot help. Fail above 90 seconds per 200 questions (scaled).
- Validate output: schema; every id once and question text unchanged; correct
  `k`; at most `k` sources; existing corpus paths, verbatim; ranges inside the
  file and 1 to 2000 characters long.
- Recall@1/3/5/10 with IoU >= 0.05. Fail below 0.80 docs or 0.50 code at 5.
- If the moulinette is present, run it with the subject's arguments. It decides;
  a difference from our figure is a warning.

### 4. Planted facts
Each run plants 20 facts, 12 in Markdown and 8 in valid Python files, in random
corpus folders.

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
- If the facts are missing, clean and index once more. If they then appear, the
  cause is a stale index: a warning here, and a fail for the incremental bonus.

### 5. Answers
- `answer_dataset` on 4 planted questions whose fact was retrieved, using the
  project's own search results. Validate the output format.
- Count answers containing the planted value. Fail at 0 of 4; warn at 1; pass
  from 2, given the subject's tolerance for the small model. **(call)**
- Print the answers as a **manual** check: coherent, grounded, on point?

### 6. Edge cases
Queries: empty, spaces only, nonsense, emoji, only digits, text that Fire parses
as a list or `None`. `k`: 0, -1, `abc`, 1000000. Datasets: missing, malformed,
wrong shape, empty list. Also: missing index, missing corpus, chunk sizes 0 and
5000, and `evaluate` with a missing file.

A clean error and a sensible empty result both pass. Fail only on a traceback, a
crash by signal, a timeout, sources returned for `k=0`, or an indexed chunk size
that yields sources over 2000 characters. Missing folders are simulated by moving
them aside in the clone.

### 7. Bonuses
The subject names no bonus commands, so the student lists theirs in
`rag-tester.toml` in the project root, or via `--config`. It is read from the
working folder, so it need not be committed. Unlisted bonuses are skipped and do
not affect the verdict.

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
- Cache speed: compare a first query with the median of three repeats, after
  warming up with another query. Under 10 % gain is **manual**, not a failure:
  start-up time can hide a real cache.

## Report

Sections as shown in the conversation: one line per check, then details for each
failure (subject reference, expected, found, command, log path), then the
verdict and seed.

## Testing the tester

- A tiny correct fake project and mini corpus must come out `READY`.
- Broken variants must each be caught by the intended check: byte offsets,
  hardcoded public answers, sources over 2000 characters, a traceback on bad
  JSON, a stale index, a stale query cache, a missing Makefile rule.
- Finally, run it on `jasuoh/42-RAG-against-the-machine` with the real data. The
  planted thresholds (reworded, semantic, answers) are provisional until then.

## Repository and CI/CD

Requested by the project owner; the details are proposals. Everything lives in
`jasuoh/RAG-tester`. The interface is still being decided, so frontend jobs
apply only if a web UI is chosen.

| Workflow | When | What |
|---|---|---|
| Checks | every push and pull request | `ruff`, `mypy --strict`, `pytest` on Python 3.10 and the newest version, Linux and macOS; frontend lint, types, tests and build |
| Self-test | every push and pull request | Runs the tester on the correct fake project and on each broken variant; every variant must be caught |
| Full rehearsal | weekly and by hand | Planted-fact and edge-case sections on the real vLLM v0.10.1 source, fetched from GitHub, against a real project |
| Release | version tag | Runs all checks, builds the package, publishes a GitHub release with notes |
| Security | pull requests and weekly | CodeQL and dependency updates through Dependabot |

- 42's datasets and moulinette are never committed, uploaded or used in CI.
- Workflows get read-only permissions, except the release job.
- Also: README with badges and a sample report, issue forms, a pull request
  template, a contributing guide, a changelog and a license.
- Branch protection is a repository setting the owner has to switch on.

## Working agreements and agent setup

Decided by the project owner:
- Push only to `jasuoh/RAG-tester`. Every other repository, including the RAG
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

- Running a project executes its code with the user's permissions.
- A full run takes minutes and several GB of disk for torch and the models.
- Real attachments are still to be supplied. Everything before the final run can
  be built with the mini corpus.

## Left to the builder

Module layout, templates and sentence pairs, log format, wording and time limits
for commands without one in the subject.
