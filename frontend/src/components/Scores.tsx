import type { Check, Status } from "../api/client";
import { clock } from "../words";
import type { FactState } from "./FactBall";
import { StatusIcon } from "./StatusIcon";

interface Score {
  check: Check;
  name: string;
  value: string;
  limit: string;
  /** Both from 0 to 1, where the bar ends and where the limit is marked. */
  part: number;
  mark?: number;
}

const BARS: Partial<Record<Status, string>> = { pass: "bg-found", warn: "bg-fact", fail: "bg-bad" };
const percent = (part: number) => `${(Math.min(1, Math.max(0, part)) * 100).toFixed(1)}%`;

function recall(name: string, check: Check | undefined): Score | undefined {
  const value = (check?.details?.recall as Record<string, number> | undefined)?.["5"];
  const bar = check?.details?.bar;
  if (!check || value === undefined || typeof bar !== "number") return undefined;
  return { check, name, value: percent(value), limit: `At least ${bar * 100}%`, part: value, mark: bar };
}

function time(name: string, check: Check | undefined, passes: number, limit: string): Score | undefined {
  const seconds = check?.details?.seconds;
  if (!check || typeof seconds !== "number") return undefined;
  // It fails at twice the time it should take, so that is a full bar.
  return { check, name, value: seconds < 10 ? `${seconds.toFixed(1)} s` : clock(seconds), limit, part: seconds / (2 * passes), mark: 0.5 };
}

/** What happened to each made-up fact. */
export function plantedFacts(checks: Check[]): FactState[] {
  const facts = checks.find((check) => check.id === "planted.exact")?.details?.facts;
  return Array.isArray(facts) ? facts.map((fact) => (fact as { state: FactState }).state) : [];
}

export function scores(checks: Check[]): Score[] {
  const get = (id: string) => checks.find((check) => check.id === id);
  const facts = plantedFacts(checks);
  const found = facts.filter((fact) => fact === "found").length;
  const planted = get("planted.exact");
  return [
    recall("Recall@5 in docs", get("public.recall_docs")),
    recall("Recall@5 in code", get("public.recall_code")),
    planted && facts.length > 0
      ? { check: planted, name: "Hidden facts", value: `${found} of ${facts.length}`, limit: "80% docs, 50% code", part: found / facts.length }
      : undefined,
    time("Indexing", get("index.time"), 300, "At most 5 minutes"),
    time("Searching", get("public.time"), 90, "At most 90 s"),
  ].filter((score) => score !== undefined);
}

/** The numbers a defense is about, each with the limit it is measured against. */
export function Scores({ checks, onSelect, columns = "sm:grid-cols-2 lg:grid-cols-[repeat(auto-fit,minmax(170px,1fr))]" }: { checks: Check[]; onSelect: (check: Check) => void; columns?: string }) {
  return (
    <ul className={`grid grid-cols-1 gap-x-3 gap-y-1 ${columns}`}>
      {scores(checks).map(({ check, name, value, limit, part, mark }) => (
        <li key={name}>
          <button type="button" onClick={() => onSelect(check)} className="flex h-full w-full flex-col rounded-2xl px-4 py-3 text-left hover:bg-selected">
            <span className="flex justify-between gap-2 text-mute">
              {name}
              <StatusIcon status={check.status} />
            </span>
            <b className="silver mt-1 w-fit text-[32px] leading-tight font-semibold tracking-tight tabular-nums">{value}</b>
            <span className="relative mt-3 mb-2 block h-2 w-full rounded-full bg-code" aria-hidden>
              <span className={`absolute inset-y-0 left-0 rounded-full ${BARS[check.status] ?? "bg-mute"}`} style={{ width: percent(part) }} />
              {mark !== undefined && <span className="absolute -inset-y-1 w-0.5 rounded-full bg-ink" style={{ left: percent(mark) }} />}
            </span>
            <span className="text-[14.5px] text-mute">{limit}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
