import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Compare } from "../src/pages/Compare";
import { History } from "../src/pages/History";

const run = (id: number, more: object = {}) => ({
  id, project_name: "rag", state: "finished", verdict: "ready", reason: null, mode: "quick", seed: 7, commit: "abcdef0123",
  created_at: "2026-01-01T10:00:00Z", started_at: "2026-01-01T10:00:00Z", finished_at: "2026-01-01T10:09:00Z", ...more,
});

const show = (page: React.ReactNode, answer: unknown) => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(answer))));
  render(<QueryClientProvider client={new QueryClient()}>{page}</QueryClientProvider>);
};

afterEach(() => vi.unstubAllGlobals());

test("two runs can be compared, the older one first", async () => {
  show(<History />, [run(3), run(2), run(1, { state: "cancelled", verdict: null })]);
  const boxes = await screen.findAllByRole("checkbox");
  expect(boxes).toHaveLength(2);
  expect(screen.queryByRole("link", { name: "Compare" })).toBeNull();
  await userEvent.click(boxes[0]!);
  await userEvent.click(boxes[1]!);
  expect(screen.getByRole("link", { name: "Compare" }).getAttribute("href")).toBe("/compare/2/3");
});

test("an empty history says what to do", async () => {
  show(<History />, []);
  expect(await screen.findByText(/first rehearsal/)).toBeTruthy();
});

test("a comparison shows what changed", async () => {
  const change = { id: "setup.a", section: "setup", title: "Everything is committed", before: "fail", after: "pass", found_before: "a.py", found_after: "" };
  show(<Compare a={2} b={3} />, {
    a: run(2, { verdict: "not_ready" }),
    b: run(3),
    changes: { better: [change], worse: [], unchanged: 41, only_one: 2, numbers: [{ title: "Indexing is fast enough", before: "90 seconds", after: "70 seconds" }] },
  });
  expect(await screen.findByText("Everything is committed")).toBeTruthy();
  expect(screen.getByText("Nothing got worse.")).toBeTruthy();
  expect(screen.getByText("70 seconds")).toBeTruthy();
  expect(screen.getByText(/41 checks/)).toBeTruthy();
});
