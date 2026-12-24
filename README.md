# RAG tester

**A defense rehearsal for the 42 project "RAG against the machine".**

[![License: MIT](https://img.shields.io/badge/license-MIT-7a9a76)](LICENSE)

Start a rehearsal in your browser and find out whether your project would hold up,
before someone else does. You get one clear verdict: **ready**, **not ready** or
**incomplete**. Every failure comes with the exact command to repeat it.

> [!NOTE]
> **Still being built, not usable yet.** The design is finished and the code has
> just started. See [Progress](#progress) for what exists today.

## Why another tester?

Public questions can be tuned for, or even hardcoded. So each rehearsal also hides
**20 made-up facts** in the vLLM source code and asks your project to find them:

> *The Zorvex cache evicts entries after exactly 4817 seconds.*

The names and numbers are new every time. Only a pipeline that really indexes,
searches and answers can find them.

## What it will check

| Section | Question it answers |
|---|---|
| **Setup** | Does it install, lint and have everything the subject asks for? |
| **Index** | Is the whole corpus indexed in time? |
| **Public questions** | Is recall@5 at least 80% on docs and 50% on code? |
| **Planted facts** | Does it find facts that did not exist a minute ago? |
| **Edge cases** | Does `--max_chunk_size` really work? Can anything cause a traceback? |
| **Answers** | Are answers correct, grounded and readable? A grade for guidance |
| **Fuzzing** | Does it survive two minutes of random hostile input? |
| **Open data** | How well does it do on Wikipedia and real code searches? |
| **Bonuses** | Do semantic, hybrid, incremental, caching and the HTTP API work? |

The subject leaves many choices to you, and so does the tester. Time limits are
lenient because they depend on the PC, and answer style alone never fails a project.

## How it works

You need Docker and `make`. One command starts everything, and the rest happens in
the browser:

```bash
make run PROJECT=~/my-rag
```

![A rehearsal while it runs](docs/images/live.png)

Then open <http://localhost:4242> and choose a mode:

- **Quick**, about 10 minutes: the basics and the most common crashes
- **Full**, under 35 minutes: everything, including bonuses

It is made for 42 PCs:

- **Little storage:** everything large goes to goinfre.
- **Logout after 42 minutes:** finished checks are saved, and **Continue** picks up
  where the run stopped.
- **Your folder stays untouched:** it is mounted read-only, and your last commit is
  tested in a separate copy.

```mermaid
flowchart LR
    B[Your browser] <--> A[app<br>FastAPI and React]
    A <--> D[(SQLite)]
    D <--> W[worker]
    W --> C[Copy of your project]
    P[Your project<br>read-only] --> W
```

| Command | Does |
|---|---|
| `make run PROJECT=~/my-rag` | Starts the tester. Later, `make run` is enough |
| `make run DATA=~/42-files` | Also looks for 42's files in this folder |
| `make run STORAGE_DIR=/some/folder` | Uses another folder than goinfre for large files |
| `make stop` | Stops it, nothing is lost |
| `make clean` | Also deletes temporary copies |
| `make fclean` | Also deletes downloads, history and the image |

### 42's files

The vLLM corpus, the question datasets and the moulinette are **not included**. The
tester looks for them in your project, including git-ignored folders. If something
is missing, you can upload it on the page.

## Progress

- [x] Design, look and build plan
- [x] Result types and verdict
- [x] Fake student projects that test the tester
- [x] Running projects safely, database and API
- [x] Web page: start, live and report
- [x] Docker and goinfre storage
- [x] The nine sections above
- [x] Quick and Full modes, Continue, history, comparison and upload
- [x] Self-test: every broken fake project is caught by its check
- [ ] Automatic checks on GitHub (on hold)
- [ ] Trial on real projects and first release

## Working on it

You need [uv](https://docs.astral.sh/uv/) and Node 24.

```bash
cd frontend && npm ci && cd ..
make test
```

- [Design](docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md):
  what it does and why
- [Build plan](docs/superpowers/plans/2026-12-24-rag-defense-rehearsal.md): the 20 steps
- [Contributing](CONTRIBUTING.md): how to report or change something
- [Agent guide](AGENTS.md): commands and rules for contributors and AI agents

## License

[MIT](LICENSE). This is an unofficial student project and is not affiliated with 42.
