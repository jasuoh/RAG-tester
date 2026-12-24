import { useState } from "react";
import { Link, useLocation } from "wouter";
import { isActive, type Project, type Section, useProject, useRuns, useStart } from "../api/client";
import { type Bonus, BonusForm, saveBonus, savedBonus } from "../components/BonusForm";
import { StatusIcon } from "../components/StatusIcon";
import { Button, Page, Panel, Problem } from "../components/ui";
import { ago, count, SECTION_NAMES, STATE_NAMES, VERDICT_NAMES } from "../words";

const MODES = [
  { mode: "quick", name: "Quick", text: "About 10 minutes. The basics and common crashes." },
  { mode: "full", name: "Full", text: "Under 35 minutes. Everything, including bonuses." },
] as const;

const SECTIONS = Object.keys(SECTION_NAMES) as Section[];
const QUICK: Section[] = ["setup", "index", "public", "planted", "edge"];

const FILES: { name: string; keys: string[]; missing: string }[] = [
  { name: "vLLM 0.10.1", keys: ["corpus"], missing: "Not found" },
  {
    name: "Public questions",
    keys: ["docs_unanswered", "docs_answered", "code_unanswered", "code_answered"],
    missing: "Not all found, so the verdict stays incomplete",
  },
  { name: "Moulinette", keys: ["moulinette"], missing: "Not found, we calculate recall" },
];

function Facts({ items }: { items: { ok: boolean; name: string; text: string }[] }) {
  return (
    <ul>
      {items.map(({ ok, name, text }) => (
        <li key={name} className="grid grid-cols-[30px_1fr] py-2">
          <StatusIcon status={ok ? "pass" : "warn"} />
          <b className="font-semibold">{name}</b>
          <span className="col-start-2 text-[14.5px] text-mute">{text}</span>
        </li>
      ))}
    </ul>
  );
}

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

function ProjectPanel({ project }: { project: Project }) {
  const changed = project.uncommitted ?? [];
  return (
    <Panel title="Your project">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <b className="text-[21px] font-semibold break-all">{project.name}</b>
        {project.commit && project.committed_at && (
          <span className="text-mute">
            Last commit {project.commit.slice(0, 7)}, {ago(project.committed_at)}
          </span>
        )}
      </div>
      {project.problem && (
        <div className="mt-1.5">
          <Problem>{project.problem}</Problem>
        </div>
      )}
      {changed.length > 0 && (
        <p className="mt-1.5 text-fact-ink" title={changed.join("\n")}>
          {count(changed.length, "file")} not committed. We test your last commit, like the defense does.
        </p>
      )}
    </Panel>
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
  const [chosen, setPicked] = useState<Section[]>([]);
  const picked = chosen.filter((section) => offered.includes(section));
  const withBonus = mode === "full" && (picked.length === 0 || picked.includes("bonus"));

  function begin() {
    saveBonus(bonus);
    start.mutate(
      { mode, seed: seed === "" ? undefined : Number(seed), bonus, sections: picked.length ? picked : undefined },
      { onSuccess: ({ id }) => navigate(`/runs/${id}`) },
    );
  }

  return (
    <Page title="New rehearsal">
      <div className="grid items-start gap-[18px] lg:grid-cols-[1fr_360px]">
        <div className="grid gap-[18px]">
          {project.error && <Problem>{project.error.message}</Problem>}
          {view && <ProjectPanel project={view} />}
          <Panel title="How thorough?">
            <div className="grid gap-2 rounded-[20px] bg-code p-1.5 sm:grid-cols-2" role="radiogroup" aria-label="How thorough?">
              {MODES.map((item) => (
                <label
                  key={item.mode}
                  className="rounded-[15px] px-[18px] py-4 has-checked:bg-button has-checked:text-button-ink has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-fact"
                >
                  <input type="radio" name="mode" className="sr-only" checked={mode === item.mode} onChange={() => setMode(item.mode)} />
                  <b className="block text-xl font-semibold">{item.name}</b>
                  {item.text}
                </label>
              ))}
            </div>
            <details className="mt-4">
              <summary className="w-fit cursor-pointer rounded-lg text-mute">Pick single sections</summary>
              <div className="mt-3 grid gap-x-5 gap-y-1.5 sm:grid-cols-3">
                {offered.map((section) => (
                  <label key={section} className="grid cursor-pointer grid-cols-[30px_1fr]">
                    <input
                      type="checkbox"
                      className="mt-1 size-[17px] accent-fact"
                      checked={picked.includes(section)}
                      onChange={(event) => setPicked(event.target.checked ? [...picked, section] : picked.filter((item) => item !== section))}
                    />
                    {SECTION_NAMES[section]}
                  </label>
                ))}
              </div>
              <p className="mt-3 text-[14.5px] text-mute">Pick none to run all. What a section needs, such as the index, runs too.</p>
            </details>
          </Panel>
          {withBonus && (
            <Panel title="Your bonuses">
              <p className="mb-5 text-mute">
                Leave out what you did not build. A <code className="font-mono text-[13px]">rag-tester.toml</code> in your project fills this in.
              </p>
              {view?.bonus_problem && (
                <div className="mb-5">
                  <Problem>{view.bonus_problem}</Problem>
                </div>
              )}
              <BonusForm bonus={bonus} onChange={setEntered} />
            </Panel>
          )}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-3 px-1">
            {current ? (
              <Link href={`/runs/${current.id}`} className="rounded-full bg-button px-7 py-3.5 font-semibold text-button-ink">
                Watch the running rehearsal
              </Link>
            ) : (
              <Button className="px-7 py-3.5" onClick={begin} disabled={!view || view.problem != null || lowDisk || start.isPending}>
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
        </div>
        <div className="grid gap-[18px]">
          {view && (
            <>
              <Panel title="42 files">
                <Facts
                  items={FILES.map(({ name, keys, missing }) => {
                    const ok = keys.every((key) => view.files[key]);
                    return { ok, name, text: ok ? "Found" : missing };
                  })}
                />
              </Panel>
              <Panel title="Open data">
                <p className="text-[14.5px] text-mute">
                  Full rehearsals also ask questions from <Credit href="https://rajpurkar.github.io/SQuAD-explorer/">SQuAD 2.0</Credit> (CC BY-SA 4.0) and{" "}
                  <Credit href="https://github.com/Jun-jie-Huang/CoCLR">CoSQA</Credit> (C-UDA). They are downloaded once.
                </p>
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
          {runs.data && runs.data.length > 0 && (
            <Panel title="Past runs">
              <ul>
                {runs.data.slice(0, 6).map((run) => (
                  <li key={run.id}>
                    <Link href={`/runs/${run.id}`} className="-mx-3 flex justify-between gap-3 rounded-xl px-3 py-2 hover:bg-selected">
                      <b className="font-semibold">{run.verdict ? VERDICT_NAMES[run.verdict] : STATE_NAMES[run.state]}</b>
                      <span className="text-mute">{ago(run.created_at)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      </div>
    </Page>
  );
}
