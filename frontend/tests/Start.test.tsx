import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { Start } from "../src/pages/Start";

const project = { name: "rag", problem: null, commit: "abcdef123", committed_at: "2026-01-01T10:00:00Z", files: {}, free_bytes: 5e10, needed_bytes: 9e9, load: 0.1 };
const started = vi.fn();

beforeEach(() => {
  started.mockClear();
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.stubGlobal("fetch", async (url: string, options?: RequestInit) => {
    if (options?.method === "POST") started(JSON.parse(options.body as string));
    return new Response(JSON.stringify(url === "/api/project" ? project : options?.method === "POST" ? { id: 1 } : []));
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Start />
    </QueryClientProvider>,
  );
});

const box = (name: string) => screen.getByRole("checkbox", { name }) as HTMLInputElement;

test("everything runs unless something is left out", async () => {
  await screen.findByText(/^Last commit/);
  expect(box("Setup").checked).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Start full rehearsal" }));
  expect(started.mock.calls[0]![0].sections).toBeUndefined();
});

test("options are folded away until somebody wants them", async () => {
  await screen.findByText(/^Last commit/);
  const folded = [...document.querySelectorAll("details")].filter((part) => !part.open).map((part) => part.querySelector("summary")!.textContent);
  expect(folded).toEqual(["What we checkAll 9 sections", "Your bonusesNone entered", "SeedRandom"]);
});

test("the setup is open when something is missing", async () => {
  await screen.findByText(/^Last commit/);
  expect(screen.getByText(/Something to look at/).closest("details")!.open).toBe(true);
});

test("single sections can be chosen", async () => {
  await screen.findByText(/^Last commit/);
  await userEvent.click(screen.getByRole("button", { name: "Choose none" }));
  expect((screen.getByRole("button", { name: /^Start/ }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(box("Edge cases"));
  await userEvent.click(screen.getByRole("button", { name: /^Start/ }));
  expect(started.mock.calls[0]![0].sections).toEqual(["edge"]);
});

test("quick does not offer the sections it skips", async () => {
  await screen.findByText(/^Last commit/);
  await userEvent.click(screen.getByRole("radio", { name: /Quick/ }));
  expect(box("Fuzzing").disabled && !box("Fuzzing").checked).toBe(true);
  await userEvent.click(box("Setup"));
  await userEvent.click(screen.getByRole("button", { name: "Start quick rehearsal" }));
  expect(started.mock.calls[0]![0].sections).toEqual(["index", "public", "planted", "edge"]);
});
