# Ragvex

> *The Zorvex cache evicts entries after exactly 4817 seconds.*

There is no Zorvex cache. Ragvex made it up and hid it in the vLLM source code.
**Does your RAG find it?**

Ragvex rehearses your defense of the 42 project "RAG against the machine". Public
questions can be tuned for. Twenty facts that did not exist a minute ago cannot.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/live-light.png">
  <img alt="A rehearsal while it runs" src="docs/images/live-dark.png">
</picture>

## Start

You need Docker, `make` and your project as a git repository.

```bash
git clone https://github.com/jasuoh/Ragvex.git && cd Ragvex
```

```bash
make run PROJECT=~/my-rag
```

Open <http://localhost:4242> and pick **Quick** (about 10 minutes) or **Full** (under 35).
At the end you are **ready**, **not ready** or **incomplete**, and you see what to fix.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/report-light.png">
  <img alt="The report of a finished rehearsal" src="docs/images/report-dark.png">
</picture>

Fix something, commit, run it again: **All runs** draws a curve for each of your five main
numbers, and any two runs can be compared.

## What you face

| Section | What it wants to see |
|---|---|
| **Setup** | Installs, lints, and has everything the subject asks for |
| **Index** | The whole corpus, in time |
| **Public questions** | Recall@5 of 80% on docs and 50% on code |
| **Planted facts** | Twenty new ones in every run, with decoys next to them |
| **Edge cases** | Broken files and odd arguments, never a traceback |
| **Fuzzing** | Two minutes of random hostile input |
| **Open data** | Questions from Wikipedia and real code searches |
| **Answers** | Correct, grounded and readable, graded for guidance |
| **Bonuses** | Semantic, hybrid, incremental, caching, HTTP API |

Quick runs the first four and a few edge cases. A slightly slow PC, a weak answer or an
unusual design never fails you, only a clear break of the subject does.

## At 42

- **Storage:** large files go to goinfre. Without it, on a Mac or your own PC, they go to
  `storage/` in this folder. `STORAGE_DIR=/some/folder` chooses another place.
- **Logged out after 42 minutes?** Continue picks up where the run stopped.
- **Your code:** the tester works on a copy of your last commit and never changes your folder.
- **42's files:** datasets and moulinette are not included. If your project does not contain
  them, drop the zip files on the page or add `DATA=~/42-files`. They stay on your PC.
- **Only test projects you trust:** the code runs in a container, but with internet access. It
  can read the project, the folders its links point to, and past results.

`make run` starts again and `make stop` stops, nothing is lost. `make clean` also deletes
temporary copies, `make fclean` everything except the results in `reports/`.

<details>
<summary>Fill in your bonuses with a file</summary>

The subject names no commands for bonuses, so you enter yours on the page. A
`ragvex.toml` in your project does it for you:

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

</details>

## Can you trust it?

[![Checks](https://github.com/jasuoh/Ragvex/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/jasuoh/Ragvex/actions/workflows/checks.yml)

Fourteen fake projects are each broken in one way, and the right check has to catch each of them.
A correct one has to be ready with ten different seeds. If it still judges you wrongly,
[tell us](https://github.com/jasuoh/Ragvex/issues).

Want to change something? Start with [CONTRIBUTING](CONTRIBUTING.md). The reasons behind it
all are in the [design](docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md).

---

[MIT](LICENSE). An unofficial student project, not affiliated with 42. Under their own licenses:
[Inter](https://github.com/rsms/inter) and
[JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) (OFL 1.1),
[agent skills](.agents/skills/SOURCES.md) by Matt Pocock (MIT),
[SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/) (CC BY-SA 4.0) and
[CoSQA](https://github.com/Jun-jie-Huang/CoCLR) (C-UDA).
