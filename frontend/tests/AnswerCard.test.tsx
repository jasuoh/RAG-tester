import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { Answers } from "../src/components/AnswerCard";

const card = (change: object) => ({
  kind: "planted", question: "How long?", answer: "4817 seconds", reference: "It is 4817.", grade: "good",
  reason: "It has the right value", sources: [{ file_path: "data/raw/vllm-0.10.1/docs/a.md", first_character_index: 0, last_character_index: 9 }], ...change,
});

test("bad answers come first and all parts are shown", async () => {
  const cards = [card({}), card({ question: "Who?", grade: "bad", answer: "", reason: "It is empty" })];
  render(<Answers check={{ details: { answers: cards } } as never} />);
  const buttons = screen.getAllByRole("button");
  expect(buttons.map((b) => b.textContent)).toEqual([expect.stringContaining("Who?"), expect.stringContaining("How long?")]);
  expect(buttons[0]!.textContent).toContain("Bad");
  expect(screen.getByText("It is empty")).toBeTruthy();
  expect(screen.getByText("(no text)")).toBeTruthy();
  await userEvent.click(buttons[1]!);
  expect(screen.getByText("4817 seconds")).toBeTruthy();
  expect(screen.getByText("It is 4817.")).toBeTruthy();
  expect(screen.getByText("docs/a.md [0:9]")).toBeTruthy();
});
