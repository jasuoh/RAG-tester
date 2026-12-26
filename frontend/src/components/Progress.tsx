import { useState } from "react";
import { Link } from "wouter";
import type { RunWithNumbers } from "../api/client";
import { scoreChange } from "../change";
import { day } from "../words";
import { ChangeMark } from "./ChangeMark";
import { type Score, scores } from "./Scores";
import { Panel } from "./ui";

const NEWEST = 12;
const SMALLEST_SPAN = 0.2;

interface Point {
  run: RunWithNumbers;
  score: Score;
}

/** One number over all runs, oldest on the left. Pointing at a run shows its value. */
function Curve({ points }: { points: Point[] }) {
  const [pointed, setPointed] = useState<number>();
  const last = points.length - 1;
  const at = pointed ?? last;
  const { run, score } = points[at]!;
  const parts = points.map((point) => point.score.part);
  const all = score.mark === undefined ? [0, 1] : [...parts, score.mark];
  // Tiny differences must not look like big ones.
  const span = Math.max(Math.max(...all) - Math.min(...all), SMALLEST_SPAN);
  const low = (Math.max(...all) + Math.min(...all) - span) / 2;
  const x = (i: number) => (i / last) * 100;
  const y = (part: number) => 90 - ((part - low) / span) * 80;
  return (
    <li className="min-w-0">
      <span className="text-[15px] tracking-tight text-mute">{score.name}</span>
      <span className="mt-0.5 flex items-baseline justify-between gap-x-2">
        <b className="text-xl leading-tight whitespace-nowrap font-semibold tracking-tight tabular-nums sm:text-[26px]">{score.value}</b>
        {at > 0 && <ChangeMark direction={scoreChange(points[at - 1]!.score, score)} />}
      </span>
      {/* The list below holds the same values. */}
      <div className="relative mx-1.5 mt-3 h-16" aria-hidden onPointerLeave={() => setPointed(undefined)}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible">
          {score.mark !== undefined && (
            <line x1="0" x2="100" y1={y(score.mark)} y2={y(score.mark)} className="stroke-mute/60 [stroke-dasharray:3_4]" vectorEffect="non-scaling-stroke" />
          )}
          <polyline
            points={parts.map((part, i) => `${x(i)},${y(part)}`).join(" ")}
            className="fill-none stroke-accent stroke-2"
            strokeLinejoin="round"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        <span className="absolute size-2.5 -translate-1/2 rounded-full bg-accent" style={{ left: `${x(at)}%`, top: `${y(score.part)}%` }} />
        <div className="absolute -inset-x-1.5 -inset-y-2 overflow-hidden px-1.5">
        <div className="relative size-full">
        {points.map((point, i) => (
          <Link
            key={point.run.id}
            href={`/runs/${point.run.id}`}
            tabIndex={-1}
            onPointerEnter={() => setPointed(i)}
            className="absolute inset-y-0 -translate-x-1/2"
            style={{ left: `${x(i)}%`, width: `${100 / last}%` }}
          />
        ))}
        </div>
        </div>
      </div>
      <span className="mt-2 block text-[14.5px] text-mute">{pointed === undefined ? score.limit : day(run.created_at)}</span>
    </li>
  );
}

/** How the five numbers of the newest project develop from run to run. */
export function Progress({ runs }: { runs: RunWithNumbers[] }) {
  const finished = runs.filter((run) => run.state === "finished" && run.project_name === runs[0]?.project_name);
  const curves = new Map<string, Point[]>();
  for (const run of finished.toReversed())
    for (const score of scores(run.numbers)) curves.set(score.short, [...(curves.get(score.short) ?? []), { run, score }]);
  const shown = [...curves].filter(([, points]) => points.length > 1);
  if (shown.length === 0) return null;
  return (
    <Panel title="Your progress">
      <ul className="mt-4 grid grid-cols-2 gap-x-6 gap-y-8 sm:gap-x-10 xl:grid-cols-5">
        {shown.map(([name, points]) => (
          <Curve key={name} points={points.slice(-NEWEST)} />
        ))}
      </ul>
    </Panel>
  );
}
