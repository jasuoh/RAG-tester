import { expect, test } from "vitest";
import type { Check } from "../src/api/client";
import { sectionNote, sectionStatus } from "../src/components/SectionList";

const check = (status: Check["status"], mandatory: boolean) => ({ status, mandatory }) as Check;

test("a skipped extra does not hide that the rest passed", () => {
  expect(sectionStatus([check("pass", true), check("skipped", false)])).toBe("pass");
  expect(sectionStatus([check("pass", true), check("skipped", true)])).toBe("skipped");
  expect(sectionStatus([check("skipped", false)])).toBe("skipped");
});

test("a section where nothing ran does not count passes", () => {
  expect(sectionNote([check("skipped", false)])).toBe("Not run");
  expect(sectionNote([])).toBe("Not run");
  expect(sectionNote([check("pass", true), check("skipped", false)])).toBe("1 check passed");
});
