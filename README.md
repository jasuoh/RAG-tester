# RAG tester

**A defense rehearsal for the 42 project "RAG against the machine".**

[![License: MIT](https://img.shields.io/badge/license-MIT-7a9a76)](LICENSE)

Start a rehearsal in your browser and find out whether your project would hold up,
before someone else does. You get one clear verdict: **ready**, **not ready** or
**incomplete**. Every failure comes with the exact command to repeat it.

## Start

You need Docker, `make` and your project as a git repository:

```bash
git clone https://github.com/jasuoh/RAG-tester.git && cd RAG-tester
```

```bash
make run PROJECT=~/my-rag
```

Then open <http://localhost:4242>. Everything else happens there. Choose a mode:

- **Quick**, about 10 minutes: the basics and the most common crashes
- **Full**, under 35 minutes: everything, including bonuses

The first run also downloads your project's packages and models. For a real "ready" the
tester needs the public question datasets from 42, see [42's files](#42s-files).

## Why another tester?

Public questions can be tuned for, or even hardcoded. So each rehearsal also hides
**20 made-up facts** in the vLLM source code and asks your project to find them:

> *The Zorvex cache evicts entries after exactly 4817 seconds.*

The names and numbers are new every time. Only a pipeline that really indexes,
searches and answers can find them.

## What it checks

| Section | Question it answers | Quick |
|---|---|---|
| **Setup** | Does it install, lint and have everything the subject asks for? | yes |
| **Index** | Is the whole corpus indexed in time? | yes |
| **Public questions** | Is recall@5 at least 80% on docs and 50% on code? | yes |
| **Planted facts** | Does it find facts that did not exist a minute ago? | yes |
| **Edge cases** | Does `--max_chunk_size` really work? Can anything cause a traceback? | a few |
| **Answers** | Are answers correct, grounded and readable? | |
| **Fuzzing** | Does it survive two minutes of random hostile input? | |
| **Open data** | How well does it do on Wikipedia and real code searches? | |
| **Bonuses** | Do semantic, hybrid, incremental, caching and the HTTP API work? | |

## How it judges

- **Fails** are clear breaks of the subject: a traceback, a wrong format, a source over
  2000 characters, recall below the bar.
- **Warnings** are worth a look and never change the verdict: slow on this PC, a README
  point missing, recall just above the bar.
- **Time limits are lenient**, because they depend on the PC. Indexing passes up to
  5 minutes and only fails after 10.
- **Answers get a grade** (good, weak, bad) for guidance. The small model may be wrong
  sometimes: only not a single correct answer fails.
- **Your design is yours.** Chunking, extra commands and extra models are not judged.

The tester tests itself, too: 15 fake projects are each broken in one way, and each must be
caught by the right check. A correct one must be ready with ten different seeds.

## Made for 42 PCs

- **Little storage:** everything large goes to goinfre.
- **Logout after 42 minutes:** finished checks are saved, and **Continue** picks up
  where the run stopped.
- **Your folder stays untouched:** it is mounted read-only, and your last commit is
  tested in a separate copy. Commit first, or your latest changes are not tested.
- **Past runs** stay on the page, and you can compare two of them.

| Command | Does |
|---|---|
| `make run PROJECT=~/my-rag` | Starts the tester. Later, `make run` is enough |
| `make run DATA=~/42-files` | Also looks for 42's files in this folder |
| `make run STORAGE_DIR=/some/folder` | Uses another folder than goinfre for large files |
| `make stop` | Stops it, nothing is lost |
| `make clean` | Also deletes temporary copies |
| `make fclean` | Also deletes downloads and the image. Results stay in `reports/` |

### 42's files

42's datasets and moulinette are **not included**. The tester looks for them in your
project, including git-ignored folders. If something is missing, drop the zip files on the
page. They stay on your PC. The vLLM source is downloaded from GitHub if you do not have it.

### Bonuses

The subject does not name commands for them, so you enter yours on the page. **Try it** runs
one right away. To save typing, put a `rag-tester.toml` in your project:

```toml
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
```

## How it works

```mermaid
flowchart LR
    B[Your browser] <--> A[app<br>FastAPI and React]
    A <--> D[(SQLite)]
    D <--> W[worker]
    W --> C[Copy of your project]
    P[Your project<br>read-only] --> W
```

![A rehearsal while it runs](docs/images/live.png)

The page is only reachable from your own PC. Your project runs in a container without
special rights, but with internet access, because it has to download its models. Only test
projects whose code you trust.

## Working on it

- [Contributing](CONTRIBUTING.md): how to report or change something
- [Design](docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md):
  what it does and why
- [Glossary](GLOSSARY.md): what words such as hit and decoy mean
- [Agent guide](AGENTS.md): commands and rules for contributors and AI agents

**Status:** all sections work. Still to come: trials on 42 PCs and with more projects, then
the first release.

## License

[MIT](LICENSE). This is an unofficial student project and is not affiliated with 42.

Not ours, with their own licenses: the fonts
[Instrument Sans](https://github.com/Instrument/instrument-sans) and
[Commit Mono](https://github.com/eigilnikolajsen/commit-mono) (OFL 1.1), the
[agent skills](.agents/skills/SOURCES.md) from Matt Pocock (MIT), and the data that a Full run
downloads: [SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/) (CC BY-SA 4.0) and
[CoSQA](https://github.com/Jun-jie-Huang/CoCLR) (C-UDA).
