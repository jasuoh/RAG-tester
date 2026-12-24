import { useState } from "react";
import { Link } from "wouter";
import { type Check, type RunView, type Section, useContinue } from "../api/client";
import { Answers } from "../components/AnswerCard";
import { Facts } from "../components/FileMap";
import { Findings } from "../components/Findings";
import { Misses } from "../components/Misses";
import { CommandBox } from "../components/CommandBox";
import { sectionNote, sectionStatus, SectionList } from "../components/SectionList";
import { StatusIcon } from "../components/StatusIcon";
import { Button, Page, Problem } from "../components/ui";
import { clock, count, MODE_NAMES, SECTION_NAMES, STATE_NAMES, VERDICT_NAMES } from "../words";

function subline(run: RunView, failures: number, warnings: number): string {
  if (run.state === "interrupted") return run.reason ?? "The tester was stopped before the end.";
  if (run.state === "cancelled") return "You stopped this rehearsal, so there is no verdict.";
  if (run.verdict === "ready") return warnings ? "No mandatory check failed. Read the warnings before your defense." : "No mandatory check failed.";
  if (run.verdict === "incomplete" && !run.checks.some((check) => check.mandatory !== false && check.status === "skipped"))
    return "Nothing failed, but you did not pick every section, so there is no clear answer.";
  if (run.verdict === "incomplete") return "Some mandatory checks could not run, so there is no clear answer.";
  return `${count(failures, "thing")} to fix before your defense`;
}

function Details({ check }: { check: Check }) {
  const facts = [
    ["Expected", check.expected],
    ["Found", check.found],
    ["Subject", check.subject_ref && `Chapter ${check.subject_ref}`],
  ].filter(([, value]) => value);
  return (
    <div className="grid gap-4 pt-1 pb-4 sm:pl-[30px]">
      <dl className="grid gap-x-5 gap-y-1.5 sm:grid-cols-[90px_1fr]">
        {facts.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-mute">{name}</dt>
            <dd className="min-w-0 break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <Facts check={check} />
      <Answers check={check} />
      <Misses check={check} />
      <Findings check={check} />
      {(check.command || check.output) && <CommandBox command={check.command ?? null} output={check.output ?? ""} />}
    </div>
  );
}

const urgency = (check: Check) => (check.status === "fail" ? 0 : check.status === "warn" ? 1 : 2);

export function CheckList({ checks }: { checks: Check[] }) {
  const firstProblem = checks.find((check) => check.status === "fail");
  const [open, setOpen] = useState<string | undefined>(firstProblem?.id);
  return (
    <ul>
      {checks.toSorted((a, b) => urgency(a) - urgency(b)).map((check) => {
        const shown = open === check.id;
        return (
          <li key={check.id}>
            <button
              type="button"
              aria-expanded={shown}
              onClick={() => setOpen(shown ? undefined : check.id)}
              className="-mx-3 grid w-[calc(100%+1.5rem)] grid-cols-[30px_1fr_auto] rounded-xl px-3 py-2.5 text-left hover:bg-selected"
            >
              <StatusIcon status={check.status} />
              <span className="font-medium">{check.title}</span>
              <span className="self-center text-[14.5px] text-mute">{shown ? "Hide" : "Details"}</span>
            </button>
            {shown && <Details check={check} />}
          </li>
        );
      })}
    </ul>
  );
}

function Continue({ run }: { run: RunView }) {
  const go = useContinue(run.id);
  const done = run.sections.filter((section) => section.state === "finished").length;
  return (
    <div className="grid justify-items-start gap-2 sm:justify-items-end">
      <Button onClick={() => go.mutate()} disabled={go.isPending || go.isSuccess}>
        Continue
      </Button>
      <span className="text-[14.5px] text-mute">
        {done} of {count(run.planned_sections.length, "section")} saved, the rest will run
      </span>
      {go.error && <Problem>{go.error.message}</Problem>}
    </div>
  );
}

export function Report({ run }: { run: RunView }) {
  const mandatory = run.checks.filter((check) => check.mandatory !== false);
  const failures = mandatory.filter((check) => check.status === "fail");
  const warnings = mandatory.filter((check) => check.status === "warn");
  const [selected, setSelected] = useState<Section | undefined>(failures[0]?.section ?? run.planned_sections[0]);

  const items = run.planned_sections.map((section) => {
    const known = run.sections.find((item) => item.section === section);
    const checks = run.checks.filter((check) => check.section === section);
    const took = known?.finished_at ? (Date.parse(known.finished_at) - Date.parse(known.started_at)) / 1000 : undefined;
    const done = known?.state === "finished";
    return {
      section,
      status: done ? sectionStatus(checks) : ("skipped" as const),
      seconds: took,
      note: done ? sectionNote(checks) : "Not finished",
    };
  });

  const seconds = items.reduce((sum, item) => sum + (item.seconds ?? 0), 0);

  return (
    <Page
      title="RAG rehearsal"
      note={`${MODE_NAMES[run.mode]}, ${clock(seconds)}${run.commit ? `, commit ${run.commit.slice(0, 7)}` : ""}, seed ${run.seed}`}
      actions={
        <Link href="/" className="rounded-full bg-button px-5 py-2.5 text-[15px] font-semibold text-button-ink">
          New rehearsal
        </Link>
      }
    >
      <div className="grid gap-[18px] lg:grid-cols-[300px_minmax(0,1fr)]">
        <section className="glass flex flex-wrap items-center gap-x-9 gap-y-4 px-6 py-7 md:px-9 lg:col-span-2">
          <div className="mr-auto">
            <h1 className="text-3xl font-semibold tracking-tight md:text-[38px] md:leading-tight">
              {run.verdict ? VERDICT_NAMES[run.verdict] : STATE_NAMES[run.state]}
            </h1>
            <p className="text-lg text-mute">{subline(run, failures.length, warnings.length)}</p>
          </div>
          {run.state === "interrupted" && <Continue run={run} />}
          {failures.length > 0 && (
            <p>
              <b className="block font-semibold text-bad-ink">{count(failures.length, "failure")}</b>
              <span className="text-mute">{failures[0]!.title}</span>
            </p>
          )}
          {warnings.length > 0 && (
            <p>
              <b className="block font-semibold text-fact-ink">{count(warnings.length, "warning")}</b>
              <span className="text-mute">{warnings[0]!.title}</span>
            </p>
          )}
        </section>
        <SectionList items={items} selected={selected} onSelect={setSelected} />
        {selected && (
          <section className="glass px-6 py-6 md:px-8">
            <h2 className="mb-2 text-2xl font-semibold tracking-tight">{SECTION_NAMES[selected]}</h2>
            {selected === "bonus" && failures.length > 0 && (
              <p className="mb-3 text-fact-ink">42 only grades bonuses if the whole mandatory part works. Fix the failures first.</p>
            )}
            <CheckList key={selected} checks={run.checks.filter((check) => check.section === selected)} />
          </section>
        )}
      </div>
    </Page>
  );
}
