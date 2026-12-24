import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { Check } from "../src/api/client";
import { Scores, scores } from "../src/components/Scores";

const check = (id: string, status: string, details: object) => ({ id, status, details, title: id, section: "public" }) as unknown as Check;

const checks = [
  check("public.recall_docs", "pass", { recall: { "1": 0.6, "5": 0.83 }, bar: 0.8 }),
  check("index.time", "warn", { seconds: 409.3 }),
  check("public.time", "pass", { seconds: 1.6 }),
  check("planted.exact", "pass", { facts: [{ state: "found" }, { state: "missed" }] }),
];

test("the numbers come from the checks", () => {
  expect(scores(checks).map(({ name, value }) => [name, value])).toEqual([
    ["Recall@5 in docs", "83.0%"],
    ["Hidden facts", "1 of 2"],
    ["Indexing", "6:49"],
    ["Searching", "1.6 s"],
  ]);
});

test("the bar of a time is full when it fails", () => {
  const [score] = scores([check("index.time", "fail", { seconds: 600 })]);
  expect([score!.part, score!.mark]).toEqual([1, 0.5]);
});

test("checks that did not run have no number", () => {
  expect(scores([check("public.recall_docs", "skipped", {}), check("planted.exact", "skipped", {})])).toEqual([]);
});

test("a number leads to its check", async () => {
  const select = vi.fn();
  render(<Scores checks={checks} onSelect={select} />);
  await userEvent.click(screen.getByRole("button", { name: /Indexing/ }));
  expect(select).toHaveBeenCalledWith(checks[1]);
});
