import { type ReactNode, useEffect, useState } from "react";
import { type RunView, type Section, useCancel } from "../api/client";
import { useRunEvents } from "../api/useRunEvents";
import { CommandBox } from "../components/CommandBox";
import { type FactState, Spotlight } from "../components/Spotlight";
import { Results } from "../components/Results";
import { sectionNote, sectionStatus, SectionList } from "../components/SectionList";
import { Button, Page, Panel, Problem } from "../components/ui";
import { timeLeft, timeUsed } from "../time";
import { clock, count, MODE_NAMES, SECTION_NAMES } from "../words";

function useNow(): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

function Tally({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex flex-col-reverse">
      <dt className="text-mute">{name}</dt>
      <dd className="figure w-fit text-[40px] leading-none">{children}</dd>
    </div>
  );
}

function factLine(facts: FactState[]): string {
  const found = facts.filter((fact) => fact === "found").length;
  if (facts.includes("open")) return `${count(facts.length, "made-up fact")} hidden in the corpus, shown as large lines.`;
  return `${found} of ${facts.length} hidden facts found.`;
}

export function Live({ run, onEnd }: { run: RunView; onEnd: () => void }) {
  const live = useRunEvents(run.id);
  const cancel = useCancel(run.id);
  const now = useNow();
  const [output, setOutput] = useState(false);
  const [chosen, setChosen] = useState<Section>();
  useEffect(() => {
    if (live.ended) onEnd();
  }, [live.ended, onEnd]);

  const current = run.planned_sections.find((section) => live.sections[section]?.state === "running");
  const has = (status: string) => live.checks.filter((check) => check.status === status && check.mandatory !== false).length;
  const used = timeUsed(live.sections, now);
  const left = timeLeft(run.planned_sections, run.expected_s, live.sections, now);
  const minutes = Math.ceil(left / 60);
  const part = used + left > 0 ? used / (used + left) : 0;
  const items = run.planned_sections.map((section) => {
    const known = live.sections[section];
    const checks = live.checks.filter((check) => check.section === section);
    const done = known?.state === "finished";
    return {
      section,
      status: done ? sectionStatus(checks) : known ? ("running" as const) : ("waiting" as const),
      seconds: known && (known.finishedAt ?? now) - known.startedAt,
      part: known && (now - known.startedAt) / (run.expected_s[section] || 60),
      note: done ? sectionNote(checks) : known ? `${count(checks.length, "check")} so far` : undefined,
    };
  });

  return (
    <Page
      title={current ? `Checking: ${SECTION_NAMES[current]}` : "Getting ready"}
      note={<span className="text-mute">{`${MODE_NAMES[run.mode]}, ${clock(used)} so far, ${minutes > 0 ? `about ${count(minutes, "minute")} left` : "nearly done"}`}</span>}
      actions={
        <Button onClick={() => cancel.mutate()} disabled={cancel.isPending || cancel.isSuccess}>
          {cancel.isSuccess ? "Stopping" : "Stop"}
        </Button>
      }
      behind={<Spotlight facts={live.facts} paused={live.timing} pulse={{ count: live.checks.length, status: live.checks.at(-1)?.status }} />}
      below={
        <div className="mt-4 flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
          <p className="max-w-xl text-lg text-mute">
            {live.timing
              ? "Measuring speed, so the light stands still."
              : live.facts.length > 0
                ? factLine(live.facts)
                : "Finished checks are saved, even if you are logged out."}
          </p>
          <dl className="flex flex-wrap gap-x-10 gap-y-3">
            <Tally name="passed">{has("pass")}</Tally>
            {has("fail") > 0 && <Tally name="to fix">{has("fail")}</Tally>}
            {has("warn") > 0 && <Tally name={has("warn") === 1 ? "warning" : "warnings"}>{has("warn")}</Tally>}
            <Tally name={minutes === 1 ? "minute left" : "minutes left"}>{minutes}</Tally>
          </dl>
        </div>
      }
    >
      <div role="progressbar" aria-label="Rehearsal" aria-valuenow={Math.round(part * 100)} aria-valuemin={0} aria-valuemax={100} className="sr-only" />
      <div className="flex flex-col gap-6 lg:grid lg:grid-cols-2">
        <div className="order-last lg:order-none lg:col-span-2">
          <SectionList live items={items} selected={chosen ?? current} onSelect={(section) => setChosen(section === chosen ? undefined : section)} />
        </div>
        <Panel className="min-w-0 lg:self-start">
          <div className="mb-2.5 flex items-baseline justify-between gap-4">
            <h2 className="text-xl font-semibold">Running now</h2>
            <button type="button" aria-expanded={output} onClick={() => setOutput(!output)} className="text-mute underline underline-offset-3 hover:text-ink">
              {output ? "Hide output" : "Show output"}
            </button>
          </div>
          <CommandBox command={live.command} output={live.output} live commandOnly={!output} />
          {cancel.error && <Problem>{cancel.error.message}</Problem>}
        </Panel>
        <Results checks={live.checks} section={chosen} onLatest={() => setChosen(undefined)} />
      </div>
    </Page>
  );
}
