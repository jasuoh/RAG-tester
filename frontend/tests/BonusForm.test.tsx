import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { type Bonus, BonusForm, NO_BONUS } from "../src/components/BonusForm";

function Form({ start = NO_BONUS, onChange }: { start?: Bonus; onChange?: (bonus: Bonus) => void }) {
  const [bonus, setBonus] = useState(start);
  return (
    <QueryClientProvider client={new QueryClient()}>
      <BonusForm bonus={bonus} onChange={(next) => (setBonus(next), onChange?.(next))} />
    </QueryClientProvider>
  );
}

afterEach(() => vi.unstubAllGlobals());

test("collects what the student enters", async () => {
  const changed = vi.fn();
  render(<Form onChange={changed} />);
  await userEvent.type(screen.getByLabelText("Semantic search arguments"), "--method semantic");
  await userEvent.click(screen.getByLabelText("Caching"));
  const last = changed.mock.lastCall![0] as Bonus;
  expect(last.semantic?.search_args).toBe("--method semantic");
  expect(last.caching?.enabled).toBe(true);
});

test("an empty command cannot be tried", () => {
  render(<Form />);
  expect(screen.getByRole("button", { name: "Try semantic search" }).hasAttribute("disabled")).toBe(true);
});

test("try shows what the command printed", async () => {
  const answers = [{ id: 4 }, { state: "running", result: null }, { state: "finished", result: { ok: false, command: ["uv", "run"], output: "unknown flag", problem: "It ended with exit code 2" } }];
  const fetcher = vi.fn(async (_url: string, _options?: RequestInit) => new Response(JSON.stringify(answers.shift())));
  vi.stubGlobal("fetch", fetcher);
  render(<Form start={{ ...NO_BONUS, semantic: { search_args: "--wrong" } }} />);
  await userEvent.click(screen.getByRole("button", { name: "Try semantic search" }));
  expect(await screen.findByText(/Installing and indexing/)).toBeTruthy();
  await waitFor(() => expect(screen.getByText("unknown flag")).toBeTruthy(), { timeout: 4000 });
  expect(screen.getByText("It ended with exit code 2")).toBeTruthy();
  expect(JSON.parse(fetcher.mock.calls[0]![1]!.body as string)).toMatchObject({ form: "semantic", bonus: { semantic: { search_args: "--wrong" } } });
});
