import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { DataFiles } from "../src/components/DataFiles";

const ALL = { corpus: true, docs_unanswered: true, docs_answered: true, code_unanswered: true, code_answered: true, moulinette: true };

const show = (files: Record<string, boolean>) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DataFiles files={files} />
    </QueryClientProvider>,
  );

afterEach(() => vi.unstubAllGlobals());

test("nothing to add when everything is there", () => {
  show(ALL);
  expect(screen.queryByLabelText(/Add files/)).toBeNull();
});

test("a missing corpus is no problem", () => {
  show({ ...ALL, corpus: false });
  expect(screen.getByText(/downloaded from GitHub/)).toBeTruthy();
});

test("sends each chosen file and reports problems", async () => {
  const answers = [new Response(JSON.stringify({ found: ["moulinette"] })), new Response(JSON.stringify({ detail: "No file from 42 was found in this archive." }), { status: 422 })];
  const fetcher = vi.fn(async (_url: string, _options?: RequestInit) => answers.shift()!);
  vi.stubGlobal("fetch", fetcher);
  show({ ...ALL, moulinette: false });
  const files = [new File(["x"], "moulinette zip.zip"), new File(["x"], "cats.zip")];
  await userEvent.upload(screen.getByLabelText(/Add files/), files);
  expect(await screen.findByText("cats.zip: No file from 42 was found in this archive.")).toBeTruthy();
  expect(fetcher.mock.calls.map(([url]) => url)).toEqual(["/api/data/moulinette%20zip.zip", "/api/data/cats.zip"]);
  expect(fetcher.mock.calls[0]![1]!.method).toBe("PUT");
});
