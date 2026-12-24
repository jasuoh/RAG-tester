import { readFileSync } from "node:fs";
import { expect, test } from "vitest";

const css = readFileSync("src/styles/theme.css", "utf8");

test("nothing blurs what lies behind it, because that is what makes scrolling slow", () => {
  expect(css).not.toContain("backdrop-filter");
});
