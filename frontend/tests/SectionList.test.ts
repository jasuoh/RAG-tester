import { expect, test } from "vitest";
import type { Check } from "../src/api/client";
import { sectionStatus } from "../src/components/SectionList";

const check = (status: Check["status"], mandatory: boolean) => ({ status, mandatory }) as Check;

test("a skipped extra does not hide that the rest passed", () => {
  expect(sectionStatus([check("pass", true), check("skipped", false)])).toBe("pass");
  expect(sectionStatus([check("pass", true), check("skipped", true)])).toBe("skipped");
  expect(sectionStatus([check("skipped", false)])).toBe("skipped");
});
