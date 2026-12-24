import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { RunView } from "../src/api/client";
import { Report } from "../src/pages/Report";

const run = {
  id: 3,
  state: "interrupted",
  reason: "The tester was stopped.",
  verdict: null,
  mode: "quick",
  seed: 7,
  commit: null,
  created_at: "2026-01-01T10:00:00Z",
  started_at: "2026-01-01T10:00:00Z",
  finished_at: "2026-01-01T12:00:00Z",
  planned_sections: ["setup", "index", "edge"],
  sections: [{ section: "setup", state: "finished", started_at: "2026-01-01T10:00:00Z", finished_at: "2026-01-01T10:01:15Z" }],
  checks: [],
  expected_s: {},
} as unknown as RunView;

const show = (view: RunView) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Report run={view} />
    </QueryClientProvider>,
  );

afterEach(() => vi.unstubAllGlobals());

test("an interrupted run can be continued", async () => {
  const fetcher = vi.fn(async (_url: string, _options?: RequestInit) => new Response(JSON.stringify({ detail: "Your project changed since then." }), { status: 409 }));
  vi.stubGlobal("fetch", fetcher);
  show(run);
  expect(screen.getByText(/1 of 3 sections/)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  expect(fetcher.mock.calls[0]![0]).toBe("/api/runs/3/continue");
  expect(await screen.findByText("Your project changed since then.")).toBeTruthy();
});

test("the time is what the sections took", () => {
  show(run);
  expect(screen.getByText(/Quick, 1:15/)).toBeTruthy();
});

test("a finished run cannot be continued", () => {
  show({ ...run, state: "finished", verdict: "ready" });
  expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
});

test("details stand beside the list where there is room", async () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("min-width"), addEventListener() {}, removeEventListener() {} }));
  const checks = ["One", "Two"].map((title) => ({ id: title, title, section: "setup", status: "pass", found: `${title} was found` }));
  show({ ...run, state: "finished", verdict: "ready", checks } as unknown as RunView);
  await userEvent.click(screen.getByRole("button", { name: "Show all 2 checks" }));
  expect(screen.getByRole("region", { name: "One" }).textContent).toContain("One was found");
  await userEvent.click(screen.getByRole("button", { name: /Two/ }));
  expect(screen.getByRole("region", { name: "Two" }).textContent).toContain("Two was found");
  expect(screen.queryByText("One was found")).toBeNull();
});

test("the result stays in the bar when it is scrolled away", async () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  let seen: (entries: { isIntersecting: boolean }[]) => void = () => {};
  vi.stubGlobal("IntersectionObserver", function (callback: typeof seen) {
    seen = callback;
    return { observe() {}, disconnect() {} };
  });
  const checks = [
    { id: "public.recall_docs", title: "Docs recall", section: "public", status: "fail", details: { recall: { "5": 0.71 }, bar: 0.8 } },
    { id: "public.time", title: "Search time", section: "public", status: "pass", details: { seconds: 1.6 } },
  ];
  show({ ...run, state: "finished", verdict: "not_ready", planned_sections: ["public"], checks } as unknown as RunView);
  expect(screen.queryByRole("group", { name: "Result" })).toBeNull();
  act(() => seen([{ isIntersecting: false }]));
  const bar = screen.getByRole("group", { name: "Result" });
  expect(bar.textContent).toContain("Not ready yet");
  expect(bar.textContent).toContain("Docs71.0%");
  act(() => seen([{ isIntersecting: true }]));
  expect(screen.queryByRole("group", { name: "Result" })).toBeNull();
});

test("only what needs a look is listed at first", async () => {
  const checks = [
    { id: "a", title: "Broken", section: "setup", status: "fail" },
    { id: "b", title: "Fine", section: "setup", status: "pass" },
    { id: "c", title: "Extra", section: "setup", status: "skipped", mandatory: false },
  ];
  show({ ...run, state: "finished", verdict: "not_ready", checks } as unknown as RunView);
  expect(screen.getByRole("button", { name: /Broken ?Hide/ })).toBeTruthy();
  expect(screen.queryByText("Fine")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Show 2 more checks" }));
  expect(screen.getByText("Fine")).toBeTruthy();
  expect(screen.getByText("Extra")).toBeTruthy();
});
