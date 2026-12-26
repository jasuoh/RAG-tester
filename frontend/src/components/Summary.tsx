import type { Check } from "../api/client";
import { scores } from "./Scores";
import { StatusIcon } from "./StatusIcon";

/** The result in one line, for the bar at the top of a long report. */
export function Summary({ title, checks, onSelect }: { title: string; checks: Check[]; onSelect: (check: Check) => void }) {
  return (
    <div role="group" aria-label="Result" className="arrive flex min-w-0 items-center gap-1">
      <b className="mr-3 border-l border-mute/30 pl-3.5 font-semibold whitespace-nowrap">{title}</b>
      {scores(checks).map(({ check, short, value }) => (
        <button
          key={short}
          type="button"
          onClick={() => onSelect(check)}
          className="hidden items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[15px] whitespace-nowrap hover:bg-selected lg:flex"
        >
          <span className="-mt-[3px]">
            <StatusIcon status={check.status} />
          </span>
          <span className="text-mute">{short}</span>
          <span className="font-semibold tabular-nums">{value}</span>
        </button>
      ))}
    </div>
  );
}
