import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { CommandBox, shellCommand } from "../src/components/CommandBox";
import { Misses } from "../src/components/Misses";
import { Settings } from "../src/components/Settings";
import { StatusIcon } from "../src/components/StatusIcon";
import { applySettings } from "../src/settings";

test.each([
  ["pass", "Passed"],
  ["fail", "Failed"],
  ["warn", "Warning"],
  ["manual", "Look yourself"],
  ["skipped", "Not checked"],
  ["running", "Running"],
  ["waiting", "Waiting"],
] as const)("status %s is also a word", (status, word) => {
  render(<StatusIcon status={status} />);
  expect(screen.getByRole("img", { name: word })).toBeTruthy();
});

test("commands can be pasted into a terminal", () => {
  expect(shellCommand(["uv", "run", "it's", "", "a b", "--k=5"])).toBe(`uv run 'it'\\''s' '' 'a b' --k=5`);
});

test("copy button copies the command", async () => {
  const user = userEvent.setup();
  render(<CommandBox command={["make", "lint"]} output="fine" />);
  await user.click(screen.getByRole("button", { name: "Copy command" }));
  expect(await navigator.clipboard.readText()).toBe("make lint");
  expect(screen.getByRole("button", { name: "Copied" })).toBeTruthy();
});

test("effects can be switched off and stay off", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
  applySettings();
  expect(document.documentElement.dataset.effects).toBe("on");
  render(<Settings />);
  await userEvent.click(screen.getByRole("button", { name: "Settings" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Effects" }));
  expect(document.documentElement.dataset.effects).toBe("off");
  document.documentElement.dataset.effects = "on";
  applySettings();
  expect(document.documentElement.dataset.effects).toBe("off");
});

test("the look follows the PC until it is chosen", async () => {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: query.includes("light"),
    addEventListener() {},
    removeEventListener() {},
  }));
  applySettings();
  expect(document.documentElement.dataset.theme).toBe("light");
  render(<Settings />);
  await userEvent.click(screen.getByRole("button", { name: "Settings" }));
  await userEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement.dataset.theme).toBe("dark");
});

test("missed questions say why", () => {
  const expected = { file_path: "data/raw/a.md", first_character_index: 3, last_character_index: 9 };
  const misses = [
    { question: "One?", expected, reason: "ranked_low", rank: 7 },
    { question: "Two?", expected, reason: "wrong_part" },
    { question: "Three?", expected },
  ];
  render(<Misses check={{ id: "a", section: "public", title: "A", status: "fail", details: { misses } } as never} />);
  expect(screen.getByText("3 questions missed")).toBeTruthy();
  expect(screen.getByText("Found, but only at place 7")).toBeTruthy();
  expect(screen.getByText("Right file, but another part of it")).toBeTruthy();
  expect(screen.getByText("Not in the best 5")).toBeTruthy();
});
