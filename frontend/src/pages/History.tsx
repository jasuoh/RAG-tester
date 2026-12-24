import { useState } from "react";
import { Link } from "wouter";
import { type RunSummary, useRuns } from "../api/client";
import { StatusIcon } from "../components/StatusIcon";
import { Page, Panel, Problem } from "../components/ui";
import { day, MODE_NAMES, runName, runStatus } from "../words";

const LINK = "rounded-full silver-button px-5 py-2.5 text-[15px] font-semibold";

function Row({ run, picked, onPick }: { run: RunSummary; picked: boolean; onPick: () => void }) {
  return (
    <li className="grid grid-cols-[34px_minmax(0,1fr)] items-center">
      {run.state === "finished" ? (
        <input type="checkbox" aria-label={`Compare run ${run.id}`} checked={picked} onChange={onPick} className="size-[17px] accent-button" />
      ) : (
        <span />
      )}
      <Link
        href={`/runs/${run.id}`}
        className="grid grid-cols-[30px_minmax(0,1fr)] rounded-xl px-3 py-2.5 hover:bg-selected sm:grid-cols-[30px_170px_minmax(0,1fr)_auto] sm:gap-x-2 xl:grid-cols-[30px_minmax(0,1.3fr)_minmax(0,1.6fr)_repeat(3,minmax(0,1fr))_130px]"
      >
        <StatusIcon status={runStatus(run)} />
        <b className="font-semibold">{runName(run)}</b>
        <span className="col-start-2 min-w-0 break-words text-mute sm:col-start-auto xl:contents">
          {[
            run.project_name,
            MODE_NAMES[run.mode],
            run.commit ? `commit ${run.commit.slice(0, 7)}` : "",
            `seed ${run.seed}`,
          ].filter(Boolean).map((text, i) => (
            <span key={i} className={`not-first:before:content-[',_'] xl:text-mute xl:before:!content-none`}>
              {text}
            </span>
          ))}
        </span>
        <span className="col-start-2 text-mute sm:col-start-auto">{day(run.created_at)}</span>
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
              <Row key={run.id} run={run} picked={picked.includes(run.id)} onPick={() => pick(run.id)} />
            ))}
          </ul>
        </Panel>
      )}
    </Page>
  );
}
