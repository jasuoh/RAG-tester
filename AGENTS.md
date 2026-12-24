# Agent guide

Ragvex: a web tool in Docker that rehearses the defense of the 42 project "RAG against
the machine". Read first:

- Design: `docs/superpowers/specs/2026-12-24-rag-defense-rehearsal-design.md`
- Build plan: `docs/superpowers/plans/2026-12-24-rag-defense-rehearsal.md`

Words such as hit, decoy or slice have a fixed meaning: see `GLOSSARY.md`.

## Skills

In `.agents/skills`. Use `add-check` for every new or changed check and `run-rehearsal`
to see the tester at work. The others are copies from Matt Pocock, listed in
`SOURCES.md` there.

## Commands

Must pass before every commit (first time: `npm ci` in `frontend/`):

```bash
scripts/check.sh
```

It runs these side by side and prints only what failed:

- in `backend/`: `uv run pytest -n 4`, `uv run ruff check`, `uv run ruff format
  --check`, `uv run mypy src tests`
- in `frontend/`: `npm run lint`, `npm run types`, `npm test`, and whether
  `src/api/schema.ts` matches the API (`npm run schema` updates it)
- the headers and links of all skills

After changing a check, also run `scripts/self_test.sh`: whole rehearsals on every broken
fake project and ten seeds of the correct one, a few minutes.

Browser tests start the tester on fake projects by themselves. Run them in
`frontend/` after changing the page or the API:

```bash
npm run build && npm run e2e
```

`SHOTS=folder` saves screenshots, `THEME=light` uses the light look. To use the
page by hand, run `uv run python ../scripts/dev_server.py` in `backend/`.

## Layout

- `backend/src/rag_tester/core`: models, verdict, running student projects, reading
  their files, recall
- `backend/src/rag_tester/sections`: one file per part of a rehearsal
- `backend/src/rag_tester/planting`: made-up facts and the files that hide them
- `backend/src/rag_tester/store`: SQLite tables, migrations and `Repo`
- `backend/src/rag_tester/worker`: runs queued rehearsals
- `backend/src/rag_tester/api`: FastAPI app, live events, serves the page
- `backend/tests`: mirrors the package
- `frontend/src`: React page; `api` talks to the backend, `styles/theme.css` holds
  all colours
- `frontend/e2e`: browser tests
- `.github/workflows`: the same checks on GitHub, releases and security scans
- `docker`: image, Compose file and `prepare.sh`, which picks storage and user
- `scripts`: all checks at once, and the tester without Docker for development
- `fixtures/student`: a correct fake project; `fixtures/variants.toml` breaks it in
  one way per entry and names the check that must notice
- `fixtures/make_data.py`: writes the mini corpus and mini datasets
- `docs/superpowers`: design, look and plan
- `reports`: finished runs as JSON, git-ignored

`core`, `sections` and `planting` never import from `store`, `worker` or `api`.

## Rules

- Users see the name Ragvex. Only the Python package keeps the older name `rag_tester`.
- Push only to `jasuoh/Ragvex`. Work happens on `main`; open a pull request
  only when the owner asks.
- Commits carry only the owner's git identity: no co-author, session or tool
  lines, no model names.
- Every failed GitHub run sends the owner an email, so run the commands above before
  each push. Workflows get read-only permissions and pin actions to a commit id.
- Write the failing test first, and watch it fail.
- Never import student code; read its source with `ast` only. Never write to the
  student's folder.
- Never commit 42's datasets, corpus or moulinette. We write our own fixtures.
- Users get a web page only. `make` is their single terminal step.
- Publish only `127.0.0.1:4242`. Never mount the Docker socket. Drop all
  capabilities.
- Subject limits: sources up to 2000 characters, IoU >= 0.05, recall@5 >= 0.80
  for docs and >= 0.50 for code.
- Time limits: index passes up to 5 min, warns up to 10, then fails. Search per
  200 questions passes up to 90 s, warns up to 180 s, then fails.
- Quick takes about 10 minutes, Full under 35. Index the whole corpus at most
  twice per run.
- Page: clean and calm, text contrast at least 4.5:1, works at 390 px, fonts served
  locally, no animation library.
- Show the owner a screenshot of the real running tool after each visible step,
  never a mockup.
