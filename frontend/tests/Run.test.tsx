import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { Run } from "../src/pages/Run";

const spotlight = vi.hoisted(() => vi.fn((_props: { paused?: boolean }) => null));
vi.mock("../src/components/Spotlight", () => ({ Spotlight: spotlight }));

const report = { id: 1, state: "finished", verdict: "ready", mode: "quick", seed: 7, commit: null, planned_sections: ["setup"], sections: [], checks: [], expected_s: {} };

test.each([
  ["running", true],
  ["finished", false],
])("while another rehearsal is %s, the light of a report rests: %s", async (state, rests) => {
  vi.stubGlobal("fetch", async (url: string) => new Response(JSON.stringify(url === "/api/runs" ? [{ id: 2, state }] : report)));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Run id={1} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: "Ready" });
  await waitFor(() => expect(spotlight.mock.lastCall![0].paused).toBe(rests));
});
