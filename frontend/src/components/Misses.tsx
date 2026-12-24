import type { Check } from "../api/client";
import { count, explain, type Reason } from "../words";

interface Miss extends Reason {
  question: string;
  expected: { file_path: string; first_character_index: number; last_character_index: number };
}

const SHOWN = 10;

/** Lists the questions a search missed and why. */
export function Misses({ check }: { check: Check }) {
  const misses = (check.details?.misses ?? []) as unknown as Miss[];
  if (misses.length === 0) return null;
  const rows = (some: Miss[]) =>
    some.map((miss) => (
      <li key={miss.question} className="grid gap-x-5 py-2 sm:grid-cols-[minmax(0,1fr)_260px]">
        <span>{miss.question}</span>
        <span className="text-mute">{explain(miss)}</span>
        <code className="min-w-0 font-mono text-[13px] break-all text-mute">
          {miss.expected.file_path} [{miss.expected.first_character_index}:{miss.expected.last_character_index}]
        </code>
      </li>
    ));
  return (
    <div>
      <h3 className="font-semibold">{count(misses.length, "question")} missed</h3>
      <ul>{rows(misses.slice(0, SHOWN))}</ul>
      {misses.length > SHOWN && (
        <details>
          <summary className="cursor-pointer font-semibold">Show all</summary>
          <ul>{rows(misses.slice(SHOWN))}</ul>
        </details>
      )}
    </div>
  );
}
