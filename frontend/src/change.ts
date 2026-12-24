import type { Score } from "./components/Scores";

export type Direction = "better" | "worse" | "same";

/** The same work never takes exactly as long twice. */
const NOISE = 0.1;

/** Compares two results of the same number. */
export function scoreChange(before: Score, after: Score): Direction {
  if (before.value === after.value) return "same";
  if (before.lowerIsBetter && Math.abs(after.raw - before.raw) <= NOISE * Math.max(before.raw, after.raw)) return "same";
  return after.raw > before.raw === !before.lowerIsBetter ? "better" : "worse";
}
