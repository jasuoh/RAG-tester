# Ragvex

> *The Zorvex cache evicts entries after exactly 4817 seconds.*

There is no Zorvex cache. Ragvex made it up and hid it in the vLLM source code.
**Does your RAG find it?**

Ragvex rehearses your defense of the 42 project "RAG against the machine". Public
questions can be tuned for. Twenty facts that did not exist a minute ago cannot.

![A rehearsal while it runs](docs/images/live.png)

## Start

You need Docker, `make` and your project as a git repository.

```bash
git clone https://github.com/jasuoh/RAG-tester.git && cd RAG-tester
```

```bash
make run PROJECT=~/my-rag
```

Open <http://localhost:4242> and pick **Quick** (about 10 minutes) or **Full** (under 35).
At the end you are **ready**, **not ready** or **incomplete**, and every failure shows the
command that repeats it.

## What you face

| Section | What it wants to see |
|---|---|
| **Setup** | Installs, lints, and has everything the subject asks for |
| **Index** | The whole corpus, in time |
| **Public questions** | Recall@5 of 80% on docs and 50% on code |
| **Planted facts** | Twenty new ones in every run, with decoys next to them |
| **Edge cases** | Broken files, odd arguments, and whether `--max_chunk_size` does anything |
| **Fuzzing** | Two minutes of random hostile input |
| **Open data** | Questions from Wikipedia and real code searches |
| **Answers** | Correct, grounded and readable, graded for guidance |
| **Bonuses** | Semantic, hybrid, incremental, caching, HTTP API |

Quick runs the first four and a few edge cases. Only clear breaks of the subject fail. A
slightly slow PC, a weak answer or an unusual design does not.

## At 42

- Large files go to goinfre.
- Logged out after 42 minutes? **Continue** picks up where the run stopped.
- Your folder is never changed. The tester works on a copy of your **last commit**.
- The datasets and the moulinette are not included. If your project does not contain them,
  drop the zip files on the page. They stay on your PC.
- Your code runs in a container with internet access. It can read your project, the folders its
  links point to, and past results, so only test projects you trust.

| Command | What it does |
|---|---|
| `make run` | Start again with the same project |
| `make stop` | Stop, nothing is lost |
| `make clean` | Also delete temporary copies |
| `make fclean` | Also delete downloads and the image, but keep the results in `reports/` |

Without goinfre, on a Mac or your own PC, everything goes to `storage/` in this folder.
`STORAGE_DIR=/some/folder` chooses another place, and `DATA=~/42-files` is one more place to look
for 42's files.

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

Fourteen fake projects are each broken in one way, and the right check has to catch each of them.
A correct one has to be ready with ten different seeds. If it still judges you wrongly,
[tell us](https://github.com/jasuoh/RAG-tester/issues).

Want to change something? Start with [CONTRIBUTING](CONTRIBUTING.md). The reasons behind it
all are in the [design](docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md).

---

[MIT](LICENSE). An unofficial student project, not affiliated with 42. Under their own licenses:
[Instrument Sans](https://github.com/Instrument/instrument-sans) and
[Commit Mono](https://github.com/eigilnikolajsen/commit-mono) (OFL 1.1),
[agent skills](.agents/skills/SOURCES.md) by Matt Pocock (MIT),
[SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/) (CC BY-SA 4.0) and
[CoSQA](https://github.com/Jun-jie-Huang/CoCLR) (C-UDA).
