import { useEffect, useState } from "react";
import { type RunView, useCancel } from "../api/client";
import { useRunEvents } from "../api/useRunEvents";
import { CommandBox } from "../components/CommandBox";
import { FactBall, type FactState } from "../components/FactBall";
import { sectionNote, sectionStatus, SectionList } from "../components/SectionList";
import { StatusIcon } from "../components/StatusIcon";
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

function factLine(facts: FactState[]): string {
  const found = facts.filter((fact) => fact === "found").length;
  if (facts.includes("open")) return `${count(facts.length, "made-up fact")} hidden in the corpus, shown as large dots.`;
  return `${found} of ${facts.length} hidden facts found.`;
}

export function Live({ run, onEnd }: { run: RunView; onEnd: () => void }) {
  const live = useRunEvents(run.id);
  const cancel = useCancel(run.id);
  const now = useNow();
  useEffect(() => {
    if (live.ended) onEnd();
  }, [live.ended, onEnd]);

  const current = run.planned_sections.find((section) => live.sections[section]?.state === "running");
  const problems = live.checks.filter((check) => check.status === "fail").length;
  const used = timeUsed(live.sections, now);
  const minutes = Math.ceil(timeLeft(run.planned_sections, run.expected_s, live.sections, now) / 60);
  const items = run.planned_sections.map((section) => {
    const known = live.sections[section];
    const checks = live.checks.filter((check) => check.section === section);
    const done = known?.state === "finished";
    return {
      section,
      status: done ? sectionStatus(checks) : known ? ("running" as const) : ("waiting" as const),
      seconds: known && (known.finishedAt ?? now) - known.startedAt,
      note: done ? sectionNote(checks) : known ? `${count(checks.length, "check")} so far` : undefined,
    };
  });

  return (
    <Page
      title="RAG rehearsal"
      note={`${MODE_NAMES[run.mode]}, ${clock(used)} so far, ${minutes > 0 ? `about ${count(minutes, "minute")} left` : "nearly done"}`}
      actions={
        <Button onClick={() => cancel.mutate()} disabled={cancel.isPending || cancel.isSuccess}>
          {cancel.isSuccess ? "Stopping" : "Stop"}
        </Button>
      }
    >
      <div className="grid gap-[18px] lg:grid-cols-[300px_minmax(0,1fr)_minmax(0,1fr)]">
        <div className="order-last grid lg:order-none lg:row-span-2">
          <SectionList items={items} selected={current} />
        </div>
        <section className="glass flex flex-col justify-between gap-4 px-6 py-7 sm:min-h-[300px] sm:flex-row md:px-9 lg:col-span-2">
          <div className="flex flex-col justify-between gap-6">
            <div aria-live="polite">
              <h1 className="mb-1.5 text-3xl font-semibold tracking-tight text-balance md:text-[38px] md:leading-tight">
                {current ? `Checking: ${SECTION_NAMES[current]}` : "Getting ready"}
              </h1>
              <p className="text-lg text-mute">
                {count(live.checks.length, "check")} done, {problems ? count(problems, "failure") : "no failure"} so far
              </p>
            </div>
            <p className="text-[15px] text-mute">
              {live.timing
                ? "Measuring speed, so the ball stands still."
                : live.facts.length > 0
                  ? factLine(live.facts)
                  : "Finished checks are saved, even if you are logged out."}
            </p>
          </div>
          <div className="mx-auto h-[230px] w-[250px] shrink-0 sm:mx-0">
            <FactBall facts={live.facts} paused={live.timing} />
          </div>
        </section>
        <Panel title="Latest results">
          <ul>
            {live.checks
              .slice(-6)
              .toReversed()
              .map((check) => (
                <li key={check.id} className="grid grid-cols-[30px_1fr] py-2">
                  <StatusIcon status={check.status} />
                  <span>{check.title}</span>
                </li>
              ))}
          </ul>
          {live.checks.length === 0 && <p className="text-mute">Results appear here as soon as they are known.</p>}
        </Panel>
        <Panel title="Running now">
          <CommandBox command={live.command} output={live.output} live />
          {cancel.error && <Problem>{cancel.error.message}</Problem>}
        </Panel>
      </div>
    </Page>
  );
}
