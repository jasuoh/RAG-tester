import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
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
  expect(screen.getByRole("region", { name: "One" }).textContent).toContain("One was found");
  await userEvent.click(screen.getByRole("button", { name: /Two/ }));
  expect(screen.getByRole("region", { name: "Two" }).textContent).toContain("Two was found");
  expect(screen.queryByText("One was found")).toBeNull();
});
