import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { type FactView, Facts, FileMap } from "../src/components/FileMap";

const fact = (change: Partial<FactView> = {}): FactView => ({
  name: "Zorvex cache",
  kind: "docs",
  question: "How long?",
  sentence: "The Zorvex cache evicts entries after exactly 4817 seconds.",
  file_path: "data/raw/a/notes_1.md",
  first: 3000,
  last: 3060,
  many_bytes: false,
  state: "missed",
  reason: "wrong_part",
  returned: [{ file_path: "data/raw/a/notes_1.md", first_character_index: 0, last_character_index: 1500 }],
  lengths: { "data/raw/a/notes_1.md": 6000 },
  ...change,
});

test("places ranges and the fact by their position", () => {
  const { container } = render(<FileMap fact={fact()} />);
  const range = container.querySelector<HTMLElement>("[data-range]")!;
  expect([range.style.left, range.style.width]).toEqual(["0%", "25%"]);
  const mark = screen.getByRole("img", { name: "The fact is at 3000 to 3060 of 6000 characters" });
  expect(mark.style.left).toBe("50%");
  expect(mark.style.minWidth).toBe("6px");
});

test("shows the right file even if it was never returned", () => {
  const other = { file_path: "data/raw/b.md", first_character_index: 0, last_character_index: 10 };
  render(
    <FileMap fact={fact({ reason: "file_never_returned", returned: [other], lengths: { "data/raw/a/notes_1.md": 6000, "data/raw/b.md": 100 } })} />,
  );
  expect(screen.getByText("a/notes_1.md")).toBeTruthy();
  expect(screen.getByText("Never returned")).toBeTruthy();
  expect(screen.getByText("Place 1")).toBeTruthy();
});

test("two results in one file share a bar", () => {
  const at = (first: number) => ({ file_path: "data/raw/a/notes_1.md", first_character_index: first, last_character_index: first + 100 });
  const { container } = render(<FileMap fact={fact({ returned: [at(0), at(500)] })} />);
  expect(container.querySelectorAll("[data-range]")).toHaveLength(2);
  expect(screen.getByText("Places 1, 2")).toBeTruthy();
});

test("missed facts come first and open on click", async () => {
  render(<Facts check={{ details: { facts: [fact({ name: "Good one", state: "found" }), fact()] } } as never} />);
  const buttons = screen.getAllByRole("button");
  expect(buttons.map((b) => b.textContent)).toEqual([expect.stringContaining("Zorvex cache"), expect.stringContaining("Good one")]);
  expect(screen.getByText("Right file, but another part of it")).toBeTruthy();
  await userEvent.click(buttons[1]!);
  expect(buttons[1]!.getAttribute("aria-expanded")).toBe("true");
});
