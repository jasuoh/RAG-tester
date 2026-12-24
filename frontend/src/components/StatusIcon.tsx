import type { Status } from "../api/client";

export type ShownStatus = Status | "running" | "waiting";

/** What is fine stays quiet. Only what needs a look is filled with colour. */
const LOOKS: Record<ShownStatus, { word: string; colour: string; path?: string }> = {
  pass: { word: "Passed", colour: "bg-found/12 stroke-found-ink ring-1 ring-found/35 ring-inset", path: "M2 6.5 5 9.5 10 3" },
  fail: { word: "Failed", colour: "bg-bad stroke-mark", path: "M3 3l6 6M9 3l-6 6" },
  warn: { word: "Warning", colour: "bg-fact stroke-mark", path: "M6 2v5M6 10v.1" },
  manual: { word: "Look yourself", colour: "bg-fact stroke-mark", path: "M4 4a2 2 0 1 1 2 2.4V7.5M6 10v.1" },
  skipped: { word: "Not checked", colour: "bg-mute/12 stroke-mute ring-1 ring-mute/35 ring-inset", path: "M3 6h6" },
  running: { word: "Running", colour: "border-5 border-accent" },
  waiting: { word: "Waiting", colour: "border-[1.5px] border-mute/60" },
};

export function StatusIcon({ status, label }: { status: ShownStatus; label?: string }) {
  const { word, colour, path } = LOOKS[status];
  return (
    <span role="img" aria-label={label ?? word} title={label ?? word} className={`mt-[3px] grid size-5 shrink-0 place-items-center rounded-full ${colour}`}>
      {path && (
        <svg viewBox="0 0 12 12" className="size-[11px] fill-none stroke-2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d={path} />
        </svg>
      )}
    </span>
  );
}
