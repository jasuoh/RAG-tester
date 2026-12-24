import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import type { Check } from "../src/api/client";
import { CheckList } from "../src/pages/Report";

const check = (title: string, status: Check["status"]) => ({ id: title, title, status, section: "edge", output: "" }) as Check;

test("problems come first, otherwise the order stays", () => {
  render(<CheckList checks={[check("A", "pass"), check("B", "skipped"), check("C", "warn"), check("D", "fail"), check("E", "pass")]} />);
  const titles = screen.getAllByRole("listitem").map((item) => item.querySelector(".font-medium")!.textContent);
  expect(titles).toEqual(["D", "C", "A", "B", "E"]);
});
