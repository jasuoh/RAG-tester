import { useState } from "react";
import { Link, useLocation } from "wouter";
import { isActive, type Project, type RunSummary, type Section, useProject, useRun, useRuns, useStart } from "../api/client";
import { type Bonus, BonusForm, saveBonus, savedBonus } from "../components/BonusForm";
import { DataFiles } from "../components/DataFiles";
import { Facts } from "../components/Facts";
import { Button, Page, Panel, Problem } from "../components/ui";
import { FactBall, type FactState } from "../components/FactBall";
import { Scores } from "../components/Scores";
import { StatusIcon } from "../components/StatusIcon";
import { ago, count, runName, runStatus, SECTION_NAMES, SECTION_TEXTS } from "../words";

const MODES = [
  { mode: "quick", name: "Quick", text: "About 10 minutes. The basics and common crashes." },
  { mode: "full", name: "Full", text: "Under 35 minutes. Everything, including bonuses." },
] as const;

const SECTIONS = Object.keys(SECTION_NAMES) as Section[];
const QUICK: Section[] = ["setup", "index", "public", "planted", "edge"];

function Credit({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="text-ink underline underline-offset-2">
      {children}
    </a>
  );
}

function gigabytes(bytes: number): string {
  return `${Math.floor(bytes / 1e9)} GB`;
}

const ANSWERS = [
  { status: "pass", name: "Ready", text: "No mandatory check failed." },
  { status: "fail", name: "Not ready yet", text: "Something mandatory failed. You see what, and the command that shows it." },
  { status: "skipped", name: "Not complete", text: "Something could not be checked, such as 42's questions without their files." },
] as const;

/** The numbers of the newest finished run, or what to expect from the first. */
function LastRun({ runs }: { runs: RunSummary[] }) {
  const last = runs.find((run) => run.state === "finished");
  const run = useRun(last?.id ?? 0);
  const [, navigate] = useLocation();
  if (!last)
    return (
      <Panel title="What you get" className="flex-1">
        <ul className="grid gap-3">
          {ANSWERS.map(({ status, name, text }) => (
            <li key={name} className="grid grid-cols-[30px_1fr]">
              <StatusIcon status={status} />
              <b className="font-semibold">{name}</b>
              <span className="col-start-2 text-mute">{text}</span>
            </li>
          ))}
        </ul>
      </Panel>
    );
  return (
    <section className="glass flex-1 px-6 py-6">
      <h2 className="mb-2.5 text-lg font-semibold">
        Last result: {runName(last)}
      </h2>
      <div className="-mx-4">
        <Scores checks={run.data?.checks ?? []} columns="2xl:grid-cols-3" onSelect={() => navigate(`/runs/${last.id}`)} />
      </div>
    </section>
  );
}

/** Nothing is hidden yet, so every fact is still open. */
const HIDDEN = Array<FactState>(20).fill("open");

function ProjectHead({ project, busy }: { project: Project; busy: boolean }) {
  const changed = project.uncommitted ?? [];
  const links = project.broken_links ?? [];
  return (
    <div className="flex items-start justify-between gap-6">
      <div className="min-w-0">
        <h1 className="chrome w-fit max-w-full text-[40px] leading-tight font-semibold tracking-tight break-all md:text-[56px]">{project.name}</h1>
        {project.commit && project.committed_at && (
          <p className="text-lg text-mute">
            Last commit {project.commit.slice(0, 7)}, {ago(project.committed_at)}
          </p>
        )}
        {project.problem && (
          <div className="mt-2">
            <Problem>{project.problem}</Problem>
          </div>
        )}
        {changed.length > 0 && (
          <p className="mt-2 text-fact-ink" title={changed.join("\n")}>
            {count(changed.length, "file")} not committed. We test your last commit, like the defense does.
          </p>
        )}
        {links.length > 0 && (
          <p className="mt-2 text-fact-ink">
            {links.length === 1 ? "This link leads" : "These links lead"} nowhere: {links.join(", ")}. Was goinfre cleaned?
          </p>
        )}
      </div>
      <div className="-my-2 hidden size-[190px] shrink-0 sm:block xl:size-[150px] 2xl:size-[290px]">
        <FactBall facts={HIDDEN} paused={busy} />
      </div>
    </div>
  );
}

export function Start() {
  const project = useProject();
  const runs = useRuns();
  const start = useStart();
  const [, navigate] = useLocation();
  const [mode, setMode] = useState<"quick" | "full">("full");
  const [seed, setSeed] = useState("");
  const current = runs.data?.find((run) => isActive(run.state));
  const view = project.data;
  const lowDisk = view !== undefined && view.free_bytes < view.needed_bytes;

  const [entered, setEntered] = useState<Bonus>();
  const bonus = entered ?? view?.bonus ?? savedBonus();

  const offered = SECTIONS.filter((section) => mode === "full" || QUICK.includes(section));
  const [left, setLeft] = useState<Section[]>([]);
  const picked = offered.filter((section) => !left.includes(section));
  const withBonus = picked.includes("bonus");

  function begin() {
    saveBonus(bonus);
    start.mutate(
      { mode, seed: seed === "" ? undefined : Number(seed), bonus, sections: picked.length < offered.length ? picked : undefined },
      { onSuccess: ({ id }) => navigate(`/runs/${id}`) },
    );
  }

  return (
    <Page note="New rehearsal">
      {project.error && (
        <div className="mb-4 px-1">
          <Problem>{project.error.message}</Problem>
        </div>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_340px] xl:min-h-[calc(100dvh-8.2rem)] xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)_340px] xl:items-stretch">
        <section className="glass flex flex-col justify-between gap-8 px-6 py-7 md:px-9">
          {view && <ProjectHead project={view} busy={current !== undefined} />}
          <div className="grid gap-2 rounded-[20px] bg-code p-1.5 sm:grid-cols-2" role="radiogroup" aria-label="How thorough?">
            {MODES.map((item) => (
              <label
                key={item.mode}
                className="rounded-[15px] px-[18px] py-4 has-checked:bg-selected has-checked:outline-2 has-checked:-outline-offset-2 has-checked:outline-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
              >
                <input type="radio" name="mode" className="sr-only" checked={mode === item.mode} onChange={() => setMode(item.mode)} />
                <b className="block text-xl font-semibold">{item.name}</b>
                {item.text}
              </label>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
            {current ? (
              <Link href={`/runs/${current.id}`} className="rounded-full bg-button text-button-ink px-8 py-4 text-lg font-semibold">
                Watch the running rehearsal
              </Link>
            ) : (
              <Button className="px-8 py-4 text-lg" onClick={begin} disabled={!view || view.problem != null || lowDisk || picked.length === 0 || start.isPending}>
                Start {mode} rehearsal
              </Button>
            )}
            <label className="flex items-center gap-2.5 text-mute">
              Seed
              <input
                inputMode="numeric"
                value={seed}
                onChange={(event) => setSeed(event.target.value.replace(/\D/g, "").slice(0, 6))}
                placeholder="Random"
                className="w-28 rounded-xl bg-code px-3 py-2 text-ink placeholder:text-mute"
              />
            </label>
            {start.error && <Problem>{start.error.message}</Problem>}
          </div>
          <fieldset className="min-w-0">
            <div className="mb-3 flex items-baseline justify-between gap-4">
              <h2 className="text-lg font-semibold">What we check</h2>
              <button type="button" className="rounded-lg text-mute underline underline-offset-2" onClick={() => setLeft(picked.length ? SECTIONS : [])}>
                {picked.length ? "Choose none" : "Choose all"}
              </button>
            </div>
            <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2 2xl:grid-cols-3">
              {SECTIONS.map((section) => {
                const available = offered.includes(section);
                return (
                  <label key={section} className="grid grid-cols-[30px_1fr] content-start">
                    <input
                      type="checkbox"
                      aria-label={SECTION_NAMES[section]}
                      className="mt-0.5"
                      disabled={!available}
                      checked={picked.includes(section)}
                      onChange={(event) => setLeft(event.target.checked ? left.filter((item) => item !== section) : [...left, section])}
                    />
                    <span className={available ? "font-semibold" : "font-semibold text-mute"}>{SECTION_NAMES[section]}</span>
                    <span className="col-start-2 text-[14.5px] text-mute">{available ? SECTION_TEXTS[section] : "Only in a full rehearsal"}</span>
                  </label>
                );
              })}
            </div>
            {picked.length > 0 && picked.length < offered.length && (
              <p className="mt-4 text-[14.5px] text-mute">What a section needs, such as the index, runs too.</p>
            )}
          </fieldset>
        </section>
        <div className="flex flex-col gap-6 lg:col-start-1 xl:col-start-auto">
        <Panel title="Your bonuses">
          <p className="mb-5 text-mute">
            {withBonus ? (
              <>
                Leave out what you did not build. A <code className="font-mono text-[13px]">ragvex.toml</code> in your project fills this in.
              </>
            ) : (
              "This rehearsal skips them, but you can already try your commands."
            )}
          </p>
          {view?.bonus_problem && (
            <div className="mb-5">
              <Problem>{view.bonus_problem}</Problem>
            </div>
          )}
          <BonusForm bonus={bonus} onChange={setEntered} />
        </Panel>
        {runs.data && <LastRun runs={runs.data} />}
        </div>
        <div className="flex flex-col gap-6 lg:col-start-2 lg:row-span-2 lg:row-start-1 xl:col-start-3 xl:row-span-1">
          {view && (
            <>
              <Panel title="42 files">
                <DataFiles files={view.files} />
              </Panel>
              <Panel title="This PC">
                <Facts
                  items={[
                    { ok: !lowDisk, name: "Storage", text: `${gigabytes(view.free_bytes)} free, ${gigabytes(view.needed_bytes)} needed` },
                    { ok: view.load < 0.7, name: "Load", text: view.load < 0.7 ? "Quiet, so timings are reliable" : "Busy, so timings may be too slow" },
                  ]}
                />
              </Panel>
            </>
          )}
          <Panel title="Past runs" className="flex-1">
            {!runs.data?.length && <p className="text-mute">Your first rehearsal will appear here.</p>}
            <ul>
              {runs.data?.slice(0, 7).map((run) => (
                <li key={run.id}>
                  <Link href={`/runs/${run.id}`} className="-mx-3 grid grid-cols-[30px_1fr_auto] rounded-xl px-3 py-2 hover:bg-selected">
                    <StatusIcon status={runStatus(run)} label={runName(run)} />
                    <b className="font-semibold">{runName(run)}</b>
                    <span className="text-mute">{ago(run.created_at)}</span>
                  </Link>
                </li>
              ))}
            </ul>
            {(runs.data?.length ?? 0) > 0 && (
              <Link href="/history" className="mt-2 inline-block underline underline-offset-2">
                All runs
              </Link>
            )}
          </Panel>
          <p className="glass px-5 py-3 text-[14.5px] text-mute">
            Open data comes from <Credit href="https://rajpurkar.github.io/SQuAD-explorer/">SQuAD 2.0</Credit> (CC BY-SA 4.0) and{" "}
            <Credit href="https://github.com/Jun-jie-Huang/CoCLR">CoSQA</Credit> (C-UDA), downloaded once.
          </p>
        </div>
      </div>
    </Page>
  );
}
