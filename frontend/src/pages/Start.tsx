import { useState } from "react";
import { Link, useLocation } from "wouter";
import { isActive, type Project, type Section, useProject, useRuns, useStart } from "../api/client";
import { type Bonus, BonusForm, saveBonus, savedBonus } from "../components/BonusForm";
import { DataFiles, filesFound } from "../components/DataFiles";
import { Facts } from "../components/Facts";
import { Button, Page, Panel, Problem } from "../components/ui";
import { FactBall, type FactState } from "../components/FactBall";
import { More } from "../components/More";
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

/** Nothing is hidden yet, so every fact is still open. */
const HIDDEN = Array<FactState>(20).fill("open");

function ProjectHead({ project }: { project: Project }) {
  const changed = project.uncommitted ?? [];
  const links = project.broken_links ?? [];
  return (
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

  const bonuses = [bonus.semantic?.search_args, bonus.hybrid?.search_args, bonus.http?.command, bonus.incremental?.enabled, bonus.caching?.enabled].filter(Boolean).length;
  const busy = view !== undefined && view.load >= 0.7;
  const fine = view !== undefined && !lowDisk && !busy && filesFound(view.files);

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
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_340px] xl:min-h-[calc(100dvh-9.2rem)] xl:items-stretch">
        <section className="glass grid grid-cols-1 items-start gap-x-16 gap-y-8 px-6 py-7 md:px-12 md:py-10 xl:pt-[max(2.5rem,8dvh)] xl:grid-cols-[minmax(0,1fr)_minmax(0,0.8fr)]">
          <div className="grid min-w-0 gap-8">
          {/* Its place is kept, so that the button does not jump when it arrives. */}
          <div className="min-h-[82px]">{view && <ProjectHead project={view} />}</div>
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
            {start.error && <Problem>{start.error.message}</Problem>}
          </div>
          <div className="grid gap-1">
            <More title="What we check" note={picked.length === offered.length ? `All ${count(offered.length, "section")}` : `${picked.length} of ${count(offered.length, "section")}`}>
              <button type="button" className="mb-4 rounded-lg text-mute underline underline-offset-2" onClick={() => setLeft(picked.length ? SECTIONS : [])}>
                {picked.length ? "Choose none" : "Choose all"}
              </button>
            <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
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
              <p className="mt-5 text-[14.5px] text-mute">
                Open data comes from <Credit href="https://rajpurkar.github.io/SQuAD-explorer/">SQuAD 2.0</Credit> (CC BY-SA 4.0) and{" "}
                <Credit href="https://github.com/Jun-jie-Huang/CoCLR">CoSQA</Credit> (C-UDA), downloaded once.
              </p>
            </More>
            <More title="Your bonuses" note={bonuses > 0 ? `${bonuses} entered` : "None entered"} open={view?.bonus_problem != null}>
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
            </More>
            <More title="Seed" note={seed === "" ? "Random" : seed}>
              <p className="mb-3 text-mute">The same seed hides the same facts again.</p>
              <input
                inputMode="numeric"
                value={seed}
                onChange={(event) => setSeed(event.target.value.replace(/\D/g, "").slice(0, 6))}
                aria-label="Seed"
                placeholder="Random"
                className="w-28 rounded-xl bg-code px-3 py-2 text-ink placeholder:text-mute"
              />
            </More>
          </div>
          </div>
          <div className="sticky top-28 hidden aspect-square w-full max-w-[560px] justify-self-center xl:block">
            <FactBall facts={HIDDEN} paused={current !== undefined} />
          </div>
        </section>
        <div className={`flex flex-col gap-6 ${runs.isPending || project.isPending ? "hidden" : ""}`}>
          <Panel title="Past runs">
            {!runs.data?.length && <p className="text-mute">Your first rehearsal will appear here.</p>}
            <ul>
              {runs.data?.slice(0, 5).map((run) => (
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
          {view && (
            <section className="glass px-6 py-3">
              <More title="This PC" note={fine ? "All set" : "Something to look at"} open={lowDisk || !filesFound(view.files)}>
                <DataFiles files={view.files} />
                <Facts
                  items={[
                    { ok: !lowDisk, name: "Storage", text: `${gigabytes(view.free_bytes)} free, ${gigabytes(view.needed_bytes)} needed` },
                    { ok: !busy, name: "Load", text: busy ? "Busy, so timings may be too slow" : "Quiet, so timings are reliable" },
                  ]}
                />
              </More>
            </section>
          )}
        </div>
      </div>
    </Page>
  );
}
