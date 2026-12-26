import { fireEvent, render, screen } from "@testing-library/react";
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

test("a progress bar shows only its newest state", () => {
  render(<CommandBox command={null} output={"start\n0%\r50%\r100%\ndone\r\n"} live />);
  expect(screen.getByLabelText("Output").textContent).toBe("start\n100%\ndone\n");
});

test("the live output waits while somebody reads further up", async () => {
  const { rerender } = render(<CommandBox command={["first"]} output="one" live />);
  const box = screen.getByLabelText("Output");
  Object.defineProperties(box, { scrollHeight: { value: 500 }, clientHeight: { value: 100 } });
  box.scrollTop = 50;
  fireEvent.scroll(box);
  rerender(<CommandBox command={["second"]} output="two" live />);
  expect([box.scrollTop, box.textContent]).toEqual([50, "one"]);
  expect(screen.getByText("first")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Back to live" }));
  expect([box.scrollTop, box.textContent]).toEqual([500, "two"]);
  rerender(<CommandBox command={["second"]} output="two three" live />);
  expect(box.textContent).toBe("two three");
});

test("commands and output stay in one line and scroll sideways", () => {
  render(<CommandBox command={["uv", "run", "x".repeat(300)]} output={"y".repeat(300)} />);
  const command = screen.getByLabelText("Command");
  expect(command.className).toContain("whitespace-nowrap");
  // Somebody without a mouse has to reach the end as well.
  expect(command.tabIndex).toBe(0);
  const output = screen.getByLabelText("Output");
  expect(output.className).toMatch(/whitespace-pre(?!-wrap)/);
});

test("nothing changes while somebody reads a long line sideways", async () => {
  const { rerender } = render(<CommandBox command={["first"]} output="" live commandOnly />);
  const command = screen.getByLabelText("Command");
  command.scrollLeft = 80;
  fireEvent.scroll(command);
  rerender(<CommandBox command={["second"]} output="" live commandOnly />);
  expect(command.textContent).toBe("first");
  await userEvent.click(screen.getByRole("button", { name: "Back to live" }));
  expect(command.textContent).toBe("second");
  expect(command.scrollLeft).toBe(0);
});

test("another command starts at its beginning", () => {
  const { rerender } = render(<CommandBox command={["first"]} output="a" />);
  screen.getByLabelText("Command").scrollLeft = 80;
  screen.getByLabelText("Output").scrollLeft = 80;
  rerender(<CommandBox command={["second"]} output="b" />);
  expect(screen.getByLabelText("Command").scrollLeft).toBe(0);
  expect(screen.getByLabelText("Output").scrollLeft).toBe(0);
});

test("the settings close with a click anywhere else", async () => {
  render(<><p>Elsewhere</p><Settings /></>);
  await userEvent.click(screen.getByRole("button", { name: "Settings" }));
  await userEvent.click(screen.getByRole("radio", { name: "Blackout" }));
  expect(document.documentElement.dataset.theme).toBe("blackout");
  // Still open, so that several looks can be tried.
  expect(screen.getByRole("radio", { name: "Light" })).toBeTruthy();
  await userEvent.click(screen.getByText("Elsewhere"));
  expect(screen.queryByRole("radio", { name: "Light" })).toBeNull();
});

test("an unknown saved look falls back to the PC's", () => {
  localStorage.setItem("ragvex", JSON.stringify({ theme: "graphite" }));
  applySettings();
  expect(["dark", "light"]).toContain(document.documentElement.dataset.theme);
  localStorage.clear();
});
