import { expect, test } from "vitest";
import type { Check } from "../src/api/client";
import { scoreChange } from "../src/change";
import { scores } from "../src/components/Scores";

const recall = (value: number) => scores([{ id: "public.recall_docs", status: "pass", details: { recall: { "5": value }, bar: 0.8 } } as unknown as Check])[0]!;
const index = (seconds: number) => scores([{ id: "index.time", status: "pass", details: { seconds } } as unknown as Check])[0]!;

test("more recall is better", () => {
  expect(scoreChange(recall(0.8), recall(0.83))).toBe("better");
  expect(scoreChange(recall(0.83), recall(0.8))).toBe("worse");
  expect(scoreChange(recall(0.8301), recall(0.8302))).toBe("same");
});

test("less time is better, but a PC is never equally fast twice", () => {
  expect(scoreChange(index(400), index(200))).toBe("better");
  expect(scoreChange(index(200), index(400))).toBe("worse");
  expect(scoreChange(index(200), index(210))).toBe("same");
});
