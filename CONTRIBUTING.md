# Contributing

Reports about wrong results help most: open an issue with the check, what it said and
the seed of the run.

To change something yourself you need [uv](https://docs.astral.sh/uv/) and Node 24.

```bash
cd frontend && npm ci && cd ..
scripts/check.sh
```

`scripts/check.sh` takes about a minute and must pass before every commit. After changing a
check, also run `scripts/self_test.sh`. It takes a few minutes and rehearses with every
broken fake project. GitHub runs both again on every pull request.

- **New checks** start with a fake project that is broken in one way. The steps are in
  [.agents/skills/add-check](.agents/skills/add-check/SKILL.md).
- **Words** such as hit or decoy are defined in [GLOSSARY.md](GLOSSARY.md).
- **Folders and all rules** are in [AGENTS.md](AGENTS.md).
- **Never add** 42's datasets, corpus or moulinette, or the project of another student.
