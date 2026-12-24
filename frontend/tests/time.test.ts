import { expect, test } from "vitest";
import { timeLeft, timeUsed } from "../src/time";

const planned = ["setup", "index", "edge"] as const;
const expected = { setup: 60, index: 240, edge: 120 };

test("counts what is still to come", () => {
  expect(timeLeft([...planned], expected, {}, 0)).toBe(420);
  const sections = { setup: { state: "finished", startedAt: 0, finishedAt: 50 }, index: { state: "running", startedAt: 50 } };
  expect(timeLeft([...planned], expected, sections, 150)).toBe(140 + 120);
});

test("a slow section never takes time off the later ones", () => {
  const sections = { setup: { state: "finished", startedAt: 0, finishedAt: 9 }, index: { state: "running", startedAt: 9 } };
  expect(timeLeft([...planned], expected, sections, 9000)).toBe(120);
});

test("the pause before continuing is not counted", () => {
  const sections = { setup: { state: "finished", startedAt: 0, finishedAt: 50 }, index: { state: "running", startedAt: 8000 } };
  expect(timeUsed(sections, 8010)).toBe(60);
});
