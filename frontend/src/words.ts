import type { RunState, RunSummary, Section, Verdict } from "./api/client";

export const SECTION_NAMES: Record<Section, string> = {
  setup: "Setup",
  index: "Index",
  public: "Public questions",
  planted: "Planted facts",
  edge: "Edge cases",
  answers: "Answers",
  fuzz: "Fuzzing",
  open_data: "Open data",
  bonus: "Bonuses",
};

export const SECTION_TEXTS: Record<Section, string> = {
  setup: "Files, README, uv sync and make lint",
  index: "The whole corpus, with a stopwatch",
  public: "42's own questions and your recall",
  planted: "Made-up facts hidden in the corpus",
  edge: "Odd input that must not crash",
  answers: "Real answers, graded as a hint",
  fuzz: "Random input until something breaks",
  open_data: "Questions from SQuAD and CoSQA",
  bonus: "Whatever you built beyond the subject",
};

export const VERDICT_NAMES: Record<Verdict, string> = {
  ready: "Ready",
  not_ready: "Not ready yet",
  incomplete: "Not complete",
};

export const STATE_NAMES: Record<RunState, string> = {
  queued: "Starting",
  running: "Running",
  finished: "Finished",
  cancelled: "Stopped",
  interrupted: "Interrupted",
};

export const MODE_NAMES = { quick: "Quick", full: "Full" } as const;

export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** 75 becomes "1:15". */
export function clock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export function ago(date: string): string {
  const minutes = Math.round((Date.now() - Date.parse(date)) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${count(minutes, "minute")} ago`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `${count(hours, "hour")} ago` : `${count(Math.round(hours / 24), "day")} ago`;
}

/** "24 Dec, 18:42", in the student's own time. */
export const day = (date: string) =>
  new Date(date).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const runName = (run: RunSummary) => (run.verdict ? VERDICT_NAMES[run.verdict] : STATE_NAMES[run.state]);

export function runStatus(run: RunSummary) {
  if (run.state === "queued" || run.state === "running") return "running";
  if (run.verdict === "ready") return "pass";
  return run.verdict === "not_ready" ? "fail" : "skipped";
}

export interface Reason {
  reason?: "file_never_returned" | "wrong_part" | "ranked_low";
  rank?: number;
}

/** Why a search did not count as a hit. */
export function explain({ reason, rank }: Reason): string {
  if (reason === "ranked_low") return `Found, but only at place ${rank}`;
  if (reason === "wrong_part") return "Right file, but another part of it";
  if (reason === "file_never_returned") return "The right file was never returned";
  return "Not in the best 5";
}

/** A corpus path without the folders that are always the same. */
export const shortPath = (path: string) => path.replace(/^data\/raw\//, "").replace(/^vllm-0\.10\.1\//, "");
