import { type ReactNode, useEffect, useState } from "react";
import { type RunView, type Section, useCancel } from "../api/client";
import { useRunEvents } from "../api/useRunEvents";
import { CommandBox } from "../components/CommandBox";
import type { FactState } from "../components/FactBall";
import { MetalDrop } from "../components/MetalDrop";
import { Results } from "../components/Results";
import { sectionNote, sectionStatus, SectionList } from "../components/SectionList";
import { Button, Page, Panel, Problem } from "../components/ui";
import { timeLeft, timeUsed } from "../time";
import { setTiming } from "../timing";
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
      <dd className="w-fit text-[34px] leading-tight font-semibold tracking-tight tabular-nums">{children}</dd>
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
  const [output, setOutput] = useState(false);
  const [chosen, setChosen] = useState<Section>();
  useEffect(() => {
    if (live.ended) onEnd();
  }, [live.ended, onEnd]);

  useEffect(() => {
    setTiming(live.timing);
    return () => setTiming(undefined);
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
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[320px_minmax(0,1fr)] xl:h-[calc(100dvh-9.2rem)] xl:min-h-[640px] xl:grid-cols-[320px_minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="order-last lg:order-none lg:row-span-3 xl:row-span-1 xl:min-h-0">
          <SectionList
            items={items}
            selected={chosen ?? current}
            onSelect={(section) => setChosen(section === chosen ? undefined : section)}
            fill
          />
        </div>
        <section className="flex min-h-0 flex-col gap-5 py-3 md:px-4">
          <div aria-live="polite">
            <h1 className="chrome w-fit max-w-full mb-1 text-3xl font-semibold tracking-tight text-balance md:text-[34px] md:leading-tight 2xl:text-[46px]">
              {current ? `Checking: ${SECTION_NAMES[current]}` : "Getting ready"}
            </h1>
            <p className="text-lg text-mute">
              {live.timing
                ? "Measuring speed, so everything stands still."
                : live.facts.length > 0
                  ? factLine(live.facts)
                  : "Finished checks are saved, even if you are logged out."}
            </p>
          </div>
          <div className="relative min-h-[230px] flex-1">
            <div className="halo absolute inset-0">
              <MetalDrop facts={live.facts} paused={live.timing} pulse={{ count: live.checks.length, status: live.checks.at(-1)?.status }} />
            </div>
          </div>
          <dl className="flex flex-wrap gap-x-12 gap-y-3">
            <Tally name="passed">{has("pass")}</Tally>
            {has("fail") > 0 && <Tally name="to fix">{has("fail")}</Tally>}
            {has("warn") > 0 && <Tally name={has("warn") === 1 ? "warning" : "warnings"}>{has("warn")}</Tally>}
            <Tally name={minutes > 0 ? `${minutes === 1 ? "minute" : "minutes"} left` : "left"}>{minutes > 0 ? minutes : "Nearly done"}</Tally>
          </dl>
          <div role="progressbar" aria-label="Rehearsal" aria-valuenow={Math.round(part * 100)} aria-valuemin={0} aria-valuemax={100} className="tube h-4 shrink-0">
            <div className="tube-fill" style={{ width: `${part * 100}%` }} />
          </div>
        </section>
        <div className="flex min-h-0 flex-col gap-6">
          <Panel className={`flex min-h-0 flex-col ${output ? "xl:flex-[2]" : "shrink-0"}`}>
            <div className="mb-2.5 flex items-baseline justify-between gap-4">
              <h2 className="text-lg font-semibold">Running now</h2>
              <button type="button" aria-expanded={output} onClick={() => setOutput(!output)} className="text-mute underline underline-offset-3 hover:text-ink">
                {output ? "Hide output" : "Show output"}
              </button>
            </div>
            <CommandBox command={live.command} output={live.output} live tall commandOnly={!output} />
            {cancel.error && <Problem>{cancel.error.message}</Problem>}
          </Panel>
          <Results checks={live.checks} section={chosen} onLatest={() => setChosen(undefined)} />
        </div>
      </div>
    </Page>
  );
}
