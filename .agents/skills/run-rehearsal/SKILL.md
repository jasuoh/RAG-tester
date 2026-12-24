---
name: run-rehearsal
description: Run the real tester in a browser and look at the result. Use after changing a check or the page, or when the owner wants a screenshot.
---

# Run a rehearsal

1. **Build the page:** `npm run build` in `frontend/`.
2. **Start the tester** in `backend/`, in the background, on a free port:

   ```bash
   uv run python ../scripts/dev_server.py --port 4300
   ```

   - `--variant NAME` breaks the fake project in one way from `fixtures/variants.toml`.
   - `--project PATH --data PATH` tests a real project with 42's files. A real one
     takes 10 to 35 minutes, the fake one about one.

   It keeps running old code after an edit, so restart it. Done when
   `curl -s localhost:4300/api/project` answers.
3. **Start and wait:**

   ```bash
   curl -s -X POST localhost:4300/api/runs -H 'Content-Type: application/json' -d '{"mode": "quick"}'
   curl -s localhost:4300/api/runs/1
   ```

   Done when `state` is no longer `queued` or `running`.
4. **Read the report.** In `checks`, look at every `fail`, `warn` and `skipped`: `found`
   says why, `output` has the program's own words. An id that ends in `tester_error`
   is a bug of ours, whatever the verdict says. Done when you can explain each one.
5. **Take a screenshot** with Playwright from `frontend/` (`deviceScaleFactor: 2`,
   1440 pixels wide) of `/runs/1`, and look at it yourself before you show it.
6. **Stop the server** you started, by its process id.
