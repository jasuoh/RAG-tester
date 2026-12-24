import { useState } from "react";
import { Link } from "wouter";
import { type RunWithNumbers, useRuns } from "../api/client";
import { Progress } from "../components/Progress";
import { scores } from "../components/Scores";
import { StatusIcon } from "../components/StatusIcon";
import { Page, Panel, Problem } from "../components/ui";
import { day, MODE_NAMES, runName, runStatus } from "../words";

const LINK = "rounded-full bg-button text-button-ink px-5 py-2.5 text-[15px] font-semibold";

const COLUMNS = ["Docs", "Code", "Facts", "Index", "Search"];

function Row({ run, several, picked, onPick }: { run: RunWithNumbers; several: boolean; picked: boolean; onPick: () => void }) {
  const numbers = scores(run.numbers);
  return (
    <li className="grid grid-cols-[34px_minmax(0,1fr)] items-center">
      {run.state === "finished" ? (
        <input type="checkbox" aria-label={`Compare run ${run.id}`} checked={picked} onChange={onPick} />
      ) : (
        <span />
      )}
      <Link
        href={`/runs/${run.id}`}
        className="grid grid-cols-[30px_minmax(0,1fr)] items-center gap-y-2 rounded-xl px-3 py-3 hover:bg-selected lg:grid-cols-[30px_minmax(0,1fr)_minmax(0,1.3fr)] 2xl:grid-cols-[30px_minmax(0,1fr)_minmax(0,1.9fr)] lg:gap-x-2"
      >
        <span className="self-start">
          <StatusIcon status={runStatus(run)} />
        </span>
        <span className="min-w-0">
          <b className="font-semibold">{runName(run)}</b>
          <span className="block text-[14.5px] break-words text-mute">
            {[day(run.created_at), MODE_NAMES[run.mode], several && run.project_name].filter(Boolean).join(", ")}
          </span>
        </span>
        {numbers.length > 0 && (
          <span className="col-start-2 grid grid-cols-[repeat(auto-fill,minmax(68px,1fr))] gap-x-2 gap-y-2 lg:col-start-3 lg:grid-cols-5">
            {COLUMNS.map((name) => {
              const score = numbers.find(({ short }) => short === name);
              return score ? (
                <span key={name} className="min-w-0">
                  <span className="block text-[14.5px] text-mute">{name}</span>
                  <span className="flex items-center gap-1.5 font-semibold tabular-nums">
                    {score.value}
                    {score.check.status !== "pass" && (
                      <span className="-mt-[3px] origin-left scale-75">
                        <StatusIcon status={score.check.status} />
                      </span>
                    )}
                  </span>
                </span>
              ) : (
                <span key={name} className="max-lg:hidden" />
              );
            })}
          </span>
        )}
      </Link>
    </li>
  );
}

/** All rehearsals, newest first. Two of them can be compared. */
export function History() {
  const runs = useRuns();
  const [picked, setPicked] = useState<number[]>([]);
  // A third choice replaces the older of the two.
  const pick = (id: number) => setPicked(picked.includes(id) ? picked.filter((other) => other !== id) : [...picked.slice(-1), id]);
  const [older, newer] = picked.toSorted((a, b) => a - b);

  const several = new Set(runs.data?.map((run) => run.project_name)).size > 1;

  return (
    <Page note="Past runs">
      {runs.error && <Problem>{runs.error.message}</Problem>}
      {runs.data?.length === 0 && (
        <Panel>
          <p className="mb-5">Nothing here yet. Your first rehearsal will appear in this list.</p>
          <Link href="/" className={LINK}>
            New rehearsal
          </Link>
        </Panel>
      )}
      {runs.data && runs.data.length > 0 && (
        <div className="grid gap-6">
        <Progress runs={runs.data} />
        <Panel>
          <div className="mb-3 flex min-h-11 flex-wrap items-center justify-between gap-3">
            <p className="text-mute">Choose two finished runs to see what changed.</p>
            {newer !== undefined && (
              <Link href={`/compare/${older}/${newer}`} className={LINK}>
                Compare
              </Link>
            )}
          </div>
          <ul>
            {runs.data.map((run) => (
              <Row key={run.id} run={run} several={several} picked={picked.includes(run.id)} onPick={() => pick(run.id)} />
            ))}
          </ul>
        </Panel>
        </div>
      )}
    </Page>
  );
}
