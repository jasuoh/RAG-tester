import type { Check } from "../api/client";
import { clock } from "../words";
import type { FactState } from "./FactBall";
import { StatusIcon } from "./StatusIcon";

export interface Score {
  check: Check;
  name: string;
  /** For places with little room. */
  short: string;
  value: string;
  raw: number;
  lowerIsBetter: boolean;
  limit: string;
  /** Both from 0 to 1, where the bar ends and where the limit is marked. */
  part: number;
  mark?: number;
}

const percent = (part: number) => `${(Math.min(1, Math.max(0, part)) * 100).toFixed(1)}%`;

function recall(name: string, short: string, check: Check | undefined): Score | undefined {
  const value = (check?.details?.recall as Record<string, number> | undefined)?.["5"];
  const bar = check?.details?.bar;
  if (!check || value === undefined || typeof bar !== "number") return undefined;
  return { check, name, short, value: percent(value), raw: value, lowerIsBetter: false, limit: `At least ${bar * 100}%`, part: value, mark: bar };
}

function time(name: string, short: string, check: Check | undefined, passes: number, limit: string): Score | undefined {
  const seconds = check?.details?.seconds;
  if (!check || typeof seconds !== "number") return undefined;
  // It fails at twice the time it should take, so that is a full bar.
  return { check, name, short, value: seconds < 10 ? `${seconds.toFixed(1)} s` : clock(seconds), raw: seconds, lowerIsBetter: true, limit, part: seconds / (2 * passes), mark: 0.5 };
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
    recall("Recall@5 in docs", "Docs", get("public.recall_docs")),
    recall("Recall@5 in code", "Code", get("public.recall_code")),
    planted && facts.length > 0
      ? { check: planted, name: "Hidden facts", short: "Facts", value: `${found} of ${facts.length}`, raw: found, lowerIsBetter: false, limit: "80% docs, 50% code", part: found / facts.length }
      : undefined,
    time("Indexing", "Index", get("index.time"), 300, "At most 5 minutes"),
    time("Searching", "Search", get("public.time"), 90, "At most 90 s"),
  ].filter((score) => score !== undefined);
}

export function Bar({ score, fill = "" }: { score: Score; fill?: string }) {
  return (
    <span className="tube block h-4 w-full" aria-hidden>
      <span className={`tube-fill block ${fill}`} style={{ width: percent(score.part) }} />
      {score.mark !== undefined && <span className="absolute inset-y-1 w-0.5 -translate-x-1/2 rounded-full bg-ink" style={{ left: percent(score.mark) }} />}
    </span>
  );
}

/** The numbers a defense is about, each with the limit it is measured against. */
export function Scores({ checks, onSelect, columns = "lg:grid-cols-[repeat(auto-fit,minmax(170px,1fr))]" }: { checks: Check[]; onSelect: (check: Check) => void; columns?: string }) {
  return (
    <ul className={`grid grid-cols-2 gap-x-1 sm:gap-x-3 gap-y-1 ${columns}`}>
      {scores(checks).map((score) => (
        <li key={score.name} className="max-sm:last:odd:col-span-2">
          <button type="button" onClick={() => onSelect(score.check)} className="flex h-full w-full flex-col rounded-2xl px-2.5 py-3 sm:px-4 text-left hover:bg-selected">
            <span className="flex justify-between gap-1 text-[15px] tracking-tight text-mute">
              {score.name}
              <StatusIcon status={score.check.status} />
            </span>
            <b className="mt-1 w-fit text-[26px] leading-tight sm:text-[32px] font-semibold tracking-tight tabular-nums">{score.value}</b>
            <span className="mt-3 mb-2.5 block w-full">
              <Bar score={score} />
            </span>
            <span className="text-[14.5px] text-mute">{score.limit}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
