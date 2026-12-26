import { Link } from "wouter";
import { type Comparison, type RunSummary, useCompare } from "../api/client";
import { scoreChange } from "../change";
import { ChangeMark } from "../components/ChangeMark";
import { Bar, type Score, scores } from "../components/Scores";
import { More } from "../components/More";
import { StatusIcon } from "../components/StatusIcon";
import { Page, Panel, Problem } from "../components/ui";
import { count, day, MODE_NAMES, runName, runStatus, SECTION_NAMES } from "../words";

type Change = Comparison["changes"]["better"][number];

function RunCard({ name, run }: { name: string; run: RunSummary }) {
  return (
    <Panel title={name}>
      <Link href={`/runs/${run.id}`} className="-mx-3 grid grid-cols-[30px_1fr] rounded-xl px-3 py-2 hover:bg-selected">
        <StatusIcon status={runStatus(run)} />
        <b className="text-xl font-semibold">{runName(run)}</b>
        <span className="col-start-2 text-mute">
          {day(run.created_at)}, {MODE_NAMES[run.mode]}
          {run.commit && `, commit ${run.commit.slice(0, 7)}`}
        </span>
      </Link>
    </Panel>
  );
}

function ChangeList({ title, none, changes }: { title: string; none: string; changes: Change[] }) {
  return (
    <Panel title={title}>
      {changes.length === 0 && <p className="text-mute">{none}</p>}
      <ul>
        {changes.map((change) => (
          <li key={change.id} className="grid grid-cols-[30px_30px_minmax(0,1fr)] py-2.5">
            <StatusIcon status={change.before} />
            <StatusIcon status={change.after} />
            <span className="font-medium">{change.title}</span>
            <span className="col-start-3 text-[14.5px] break-words text-mute">
              {SECTION_NAMES[change.section]}
              {(change.found_after || change.found_before) && `: ${change.found_after || change.found_before}`}
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/** The five main numbers, each as a bar for before and one for after. */
function MainNumbers({ a, b }: { a: Score[]; b: Score[] }) {
  const pairs = a.flatMap((before) => {
    const after = b.find((score) => score.short === before.short);
    return after ? [{ before, after }] : [];
  });
  if (pairs.length === 0) return null;
  return (
    <Panel title="Numbers" className="lg:col-span-2">
      <ul className="mt-4 grid gap-x-10 gap-y-8 sm:grid-cols-2 xl:grid-cols-5">
        {pairs.map(({ before, after }) => (
          <li key={after.short}>
            <span className="flex flex-wrap items-baseline justify-between gap-x-2">
              <span className="text-[15px] tracking-tight text-mute">{after.name}</span>
              <ChangeMark direction={scoreChange(before, after)} />
            </span>
            <dl className="mt-3 grid gap-3">
              {[{ name: "Before", score: before, fill: "opacity-45" }, { name: "After", score: after, fill: "" }].map(({ name, score, fill }) => (
                <div key={name}>
                  <div className="mb-1.5 flex items-baseline justify-between">
                    <dt className="text-[14.5px] text-mute">{name}</dt>
                    <dd className={`text-lg font-semibold tabular-nums ${name === "Before" ? "text-mute" : ""}`}>{score.value}</dd>
                  </div>
                  <Bar score={score} fill={fill} />
                </div>
              ))}
            </dl>
            <span className="mt-2.5 block text-[14.5px] text-mute">{after.limit}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function OtherNumbers({ numbers }: { numbers: Comparison["changes"]["numbers"] }) {
  return (
    <section className="glass px-6 py-3 lg:col-span-2">
      <More title="More numbers" note={count(numbers.length, "number")}>
      <table className="w-full table-fixed text-left">
        <thead className="text-mute">
          <tr>
            <th className="py-2 pr-3 font-normal">Check</th>
            <th className="py-2 pr-3 font-normal">Before</th>
            <th className="py-2 font-normal">After</th>
          </tr>
        </thead>
        <tbody>
          {numbers.map(({ title, before, after }) => (
            <tr key={title} className="align-top">
              <th className="py-2 pr-3 font-medium break-words">{title}</th>
              <td className="py-2 pr-3 break-words text-mute">{before}</td>
              <td className={`py-2 break-words ${before === after ? "text-mute" : ""}`}>{after}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </More>
    </section>
  );
}

/** What changed between two rehearsals. */
export function Compare({ a, b }: { a: number; b: number }) {
  const { data, error } = useCompare(a, b);
  const main = new Set(data?.a.numbers.map((check) => check.id));
  const others = data?.changes.numbers.filter((number) => !main.has(number.id)) ?? [];
  return (
    <Page note="What changed">
      {error && <Problem>{error.message}</Problem>}
      {data && (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <RunCard name="Before" run={data.a} />
          <RunCard name="After" run={data.b} />
          <ChangeList title="Better" none="Nothing got better." changes={data.changes.better} />
          <ChangeList title="Worse" none="Nothing got worse." changes={data.changes.worse} />
          <MainNumbers a={scores(data.a.numbers)} b={scores(data.b.numbers)} />
          {others.length > 0 && <OtherNumbers numbers={others} />}
          <p className="px-1 text-mute lg:col-span-2">
            {count(data.changes.unchanged, "check")} gave the same result.
            {data.changes.only_one > 0 && ` ${count(data.changes.only_one, "check")} ran in only one of the two.`}
          </p>
        </div>
      )}
    </Page>
  );
}
