import { useRef, useState } from "react";
import { Link } from "wouter";
import { type Check, type RunView, type Section, useContinue } from "../api/client";
import { Answers } from "../components/AnswerCard";
import { Facts } from "../components/FileMap";
import { Findings } from "../components/Findings";
import { Misses } from "../components/Misses";
import { CommandBox } from "../components/CommandBox";
import { sectionNote, sectionStatus, SectionList } from "../components/SectionList";
import { StatusIcon } from "../components/StatusIcon";
import { Spotlight } from "../components/Spotlight";
import { plantedFacts, Scores, scores } from "../components/Scores";
import { Summary } from "../components/Summary";
import { useScrolledPast } from "../useScrolledPast";
import { useWide } from "../useWide";
import { Button, BUTTON, Page, Problem } from "../components/ui";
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

function Details({ check, indent }: { check: Check; indent?: boolean }) {
  const facts = [
    ["Expected", check.expected],
    ["Found", check.found],
    ["Subject", check.subject_ref && `Chapter ${check.subject_ref}`],
  ].filter(([, value]) => value);
  return (
    <div className={`grid gap-4 pt-1 pb-4 ${indent ? "sm:pl-[30px]" : ""}`}>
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

/** What passed or was only an extra can wait until somebody asks. */
const needsALook = (check: Check) => check.status !== "pass" && !(check.status === "skipped" && check.mandatory === false);

const urgency = (check: Check) => (check.status === "fail" ? 0 : check.status === "warn" ? 1 : 2);

const sorted = (checks: Check[]) => checks.toSorted((a, b) => urgency(a) - urgency(b));

interface ListProps {
  checks: Check[];
  open?: string;
  onOpen: (id?: string) => void;
  /** Details are shown elsewhere, so a click only selects. */
  beside?: boolean;
}

function CheckList({ checks, open, onOpen, beside }: ListProps) {
  return (
    <ul>
      {sorted(checks).map((check) => {
        const shown = open === check.id;
        return (
          <li key={check.id}>
            <button
              type="button"
              aria-expanded={beside ? undefined : shown}
              aria-current={beside ? shown : undefined}
              onClick={() => onOpen(shown && !beside ? undefined : check.id)}
              className={`-mx-3 grid w-[calc(100%+1.5rem)] grid-cols-[30px_1fr_auto] rounded-lg px-3 py-2.5 text-left hover:bg-selected ${beside && shown ? "bg-selected" : ""}`}
            >
              <StatusIcon status={check.status} />
              <span className="min-w-0 font-medium break-words">{check.title}</span>
              {!beside && <span className="self-center text-[14.5px] text-mute">{shown ? "Hide" : "Details"}</span>}
            </button>
            {shown && !beside && <Details check={check} indent />}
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
    <div className="mt-4 grid justify-items-start gap-2">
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

/** `resting` keeps the light still while another rehearsal measures this PC. */
export function Report({ run, resting }: { run: RunView; resting?: boolean }) {
  const mandatory = run.checks.filter((check) => check.mandatory !== false);
  const failures = mandatory.filter((check) => check.status === "fail");
  const warnings = mandatory.filter((check) => check.status === "warn");
  const first = failures[0] ?? warnings[0];
  const [selected, setSelected] = useState<Section | undefined>(first?.section ?? run.planned_sections[0]);
  const wide = useWide();
  const inSection = (section?: Section) => run.checks.filter((check) => check.section === section);
  const [open, setOpen] = useState(first?.id);
  const [all, setAll] = useState(false);
  const inList = inSection(selected);
  const shown = all ? inList : inList.filter(needsALook);
  const hidden = inList.length - shown.length;
  // Beside the list there is always room for one check.
  const beside = wide ? (shown.find((check) => check.id === open) ?? sorted(shown)[0]) : undefined;
  const facts = plantedFacts(run.checks);
  const go = (check: Check) => {
    setSelected(check.section);
    setOpen(check.id);
    if (!needsALook(check)) setAll(true);
  };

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

  const title = run.verdict ? VERDICT_NAMES[run.verdict] : STATE_NAMES[run.state];
  const top = useRef<HTMLDivElement>(null);
  const scrolled = useScrolledPast(top);
  const about = `${MODE_NAMES[run.mode]}, ${clock(seconds)}${run.commit ? `, commit ${run.commit.slice(0, 7)}` : ""}, seed ${run.seed}`;

  return (
    <Page
      title={title}
      note={scrolled ? <Summary title={title} checks={run.checks} onSelect={go} /> : undefined}
      actions={
        <Link href="/" className={`${BUTTON} max-sm:px-3!`}>
          New rehearsal
        </Link>
      }
      behind={<Spotlight facts={facts} paused={resting} lit={run.verdict === "ready"} />}
      below={
        <div ref={top} className="mt-4 flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
          <div>
            <p className="text-xl">{subline(run, failures.length, warnings.length)}</p>
            <p className="mt-1 text-mute">{about}</p>
            {run.state === "interrupted" && <Continue run={run} />}
          </div>
          <div className="flex flex-wrap gap-3 empty:hidden">
            {[
              { of: failures, word: "failure", ink: "text-bad-ink" },
              { of: warnings, word: "warning", ink: "text-fact-ink" },
            ].map(
              ({ of, word, ink }) =>
                of.length > 0 && (
                  <button key={word} type="button" onClick={() => go(of[0]!)} className="press panel max-w-sm px-4 py-3 text-left">
                    <b className={`block font-semibold ${ink}`}>{count(of.length, word)}</b>
                    {of[0]!.title}
                  </button>
                ),
            )}
          </div>
        </div>
      }
    >
      {scores(run.checks).length > 0 && (
        <section aria-label="Numbers" className="-mx-2.5 mb-6 border-b border-line pb-5 sm:-mx-4">
          <Scores checks={run.checks} onSelect={go} />
        </section>
      )}
      <div className="mb-8">
        <SectionList items={items} selected={selected} onSelect={setSelected} />
      </div>
      <div className="grid gap-x-10 gap-y-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
        {selected && (
          <section className={`self-start ${beside ? "" : "xl:col-span-2"}`}>
            <h2 className="mb-2 text-2xl font-semibold">{SECTION_NAMES[selected]}</h2>
            {selected === "bonus" && failures.length > 0 && (
              <p className="mb-3 text-fact-ink">42 only grades bonuses if the whole mandatory part works. Fix the failures first.</p>
            )}
            {shown.length === 0 && inList.length > 0 && <p className="mb-2 text-mute">{sectionNote(inList)}</p>}
            <CheckList checks={shown} open={wide ? beside?.id : open} onOpen={setOpen} beside={wide} />
            {(hidden > 0 || all) && (
              <button type="button" onClick={() => setAll(!all)} className="mt-2 text-mute underline underline-offset-3 hover:text-ink">
                {all ? "Show only what needs a look" : `Show ${shown.length ? "" : "all "}${hidden} ${shown.length ? "more " : ""}${hidden === 1 ? "check" : "checks"}`}
              </button>
            )}
          </section>
        )}
        {beside && (
          <section aria-label={beside.title} className="panel sticky top-[84px] self-start">
            <div className="max-h-[calc(100dvh-104px)] overflow-y-auto px-6 py-6">
              <h2 className="mb-3 grid grid-cols-[30px_1fr] text-xl font-semibold">
                <StatusIcon status={beside.status} />
                {beside.title}
              </h2>
              <Details key={beside.id} check={beside} />
            </div>
          </section>
        )}
      </div>
    </Page>
  );
}
