import { type ReactNode, useEffect, useState } from "react";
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

function Tally({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex flex-col-reverse">
      <dt className="text-mute">{name}</dt>
      <dd className="silver w-fit text-[34px] leading-tight font-semibold tracking-tight tabular-nums">{children}</dd>
    </div>
  );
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

  useEffect(() => {
    document.documentElement.dataset.timing = live.timing ? "on" : "off";
    return () => {
      document.documentElement.dataset.timing = "off";
    };
  }, [live.timing]);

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
      note: done ? sectionNote(checks) : known ? `${count(checks.length, "check")} so far` : undefined,
      checks,
    };
  });

  return (
    <Page
      note={`${MODE_NAMES[run.mode]}, ${clock(used)} so far, ${minutes > 0 ? `about ${count(minutes, "minute")} left` : "nearly done"}`}
      actions={
        <Button onClick={() => cancel.mutate()} disabled={cancel.isPending || cancel.isSuccess}>
          {cancel.isSuccess ? "Stopping" : "Stop"}
        </Button>
      }
    >
      <div className="grid gap-[18px] lg:grid-cols-[320px_minmax(0,1fr)] xl:h-[calc(100dvh-6.5rem)] xl:min-h-[640px] xl:grid-cols-[320px_minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="order-last lg:order-none lg:row-span-3 xl:row-span-1 xl:min-h-0 xl:overflow-y-auto">
          <SectionList items={items} selected={current} />
        </div>
        <section className="glass flex min-h-0 flex-col gap-5 px-6 py-7 md:px-9">
          <div aria-live="polite">
            <h1 className="chrome w-fit max-w-full mb-1 text-3xl font-semibold tracking-tight text-balance md:text-[34px] md:leading-tight 2xl:text-[46px]">
              {current ? `Checking: ${SECTION_NAMES[current]}` : "Getting ready"}
            </h1>
            <p className="text-lg text-mute">
              {live.timing
                ? "Measuring speed, so the ball stands still."
                : live.facts.length > 0
                  ? factLine(live.facts)
                  : "Finished checks are saved, even if you are logged out."}
            </p>
          </div>
          <div className="relative min-h-[230px] flex-1">
            <div className="absolute inset-0">
              <FactBall facts={live.facts} paused={live.timing} />
            </div>
          </div>
          <dl className="flex flex-wrap gap-x-12 gap-y-3">
            <Tally name="passed">{has("pass")}</Tally>
            <Tally name="to fix">{has("fail")}</Tally>
            <Tally name={has("warn") === 1 ? "warning" : "warnings"}>{has("warn")}</Tally>
            <Tally name={minutes > 0 ? `${minutes === 1 ? "minute" : "minutes"} left` : "left"}>{minutes > 0 ? minutes : "Nearly done"}</Tally>
          </dl>
          <div role="progressbar" aria-label="Rehearsal" aria-valuenow={Math.round(part * 100)} aria-valuemin={0} aria-valuemax={100} className="h-2 shrink-0 overflow-hidden rounded-full bg-code">
            <div className="h-full rounded-full bg-found" style={{ width: `${part * 100}%` }} />
          </div>
        </section>
        <div className="flex min-h-0 flex-col gap-[18px]">
          <Panel title="Running now" className="flex min-h-0 flex-col xl:flex-[3]">
            <CommandBox command={live.command} output={live.output} live tall />
            {cancel.error && <Problem>{cancel.error.message}</Problem>}
          </Panel>
          <Panel title="Latest results" className="xl:min-h-0 xl:flex-[2] xl:overflow-hidden">
            <ul>
              {live.checks
                .slice(-8)
                .toReversed()
                .map((check) => (
                  <li key={check.id} className="grid grid-cols-[30px_1fr] py-1.5">
                    <StatusIcon status={check.status} />
                    <span>{check.title}</span>
                  </li>
                ))}
            </ul>
            {live.checks.length === 0 && <p className="text-mute">Results appear here as soon as they are known.</p>}
          </Panel>
        </div>
      </div>
    </Page>
  );
}
