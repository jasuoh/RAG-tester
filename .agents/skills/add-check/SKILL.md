---
name: add-check
description: Add or change a check that judges student projects. Use when a rehearsal should notice something new, or a check is too strict or too lenient.
---

# Add a check

A check is only worth having if a project broken in one way turns it red and the
correct project keeps it green. So the broken project comes first.

1. **Find the rule.** Name the chapter of 42's subject or the line of the spec
   (`docs/superpowers/specs/`) the check stands for. No rule means at most a
   warning. Done when you can write the check's `subject_ref`, or know that it
   only warns.
2. **Break the fake project.** Add an entry to `fixtures/variants.toml` that edits
   `fixtures/student` in one way, and name the new check id and its status. Done
   when `uv run pytest tests/test_fixtures.py` passes in `backend/`: the broken
   project still installs and still has clean types.
3. **Write the failing test** in `backend/tests/sections/`, next to the tests of
   its section, with `expected_failure("your_variant")`. Add a second test for
   the closest honest project that must stay green. Done when you saw the first one
   fail because the check does not exist.
4. **Write the check** in `backend/src/rag_tester/sections/`. Build it with
   `ctx.result(...)`. Done when the section's tests pass, including
   `test_correct_project...`.
5. **Write for the student.** `title` says what a good project does, `expected` what
   you want, `found` what you saw, in that student's words. The page shows all three
   without changes. A new kind of `details` needs a component in
   `frontend/src/components`.
6. **Look at it.** Follow the `run-rehearsal` skill once with `--variant` and once
   without. Done when you saw the red result on the page and a green one.
7. Run `scripts/check.sh`.

Rules that catch people out:

- A command the project cannot answer is its failure. A problem in our code, a
  missing file from 42 or a full disk is not: that is `SKIPPED` or an exception.
- `mandatory=False` for bonuses and for what this PC cannot check.
- An `id` never changes later: past runs are compared by it.
