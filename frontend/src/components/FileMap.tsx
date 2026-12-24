import { useState } from "react";
import type { Check } from "../api/client";
import { count, explain, type Reason } from "../words";
import { StatusIcon } from "./StatusIcon";

interface Range {
  file_path: string;
  first_character_index: number;
  last_character_index: number;
}

export interface FactView extends Reason {
  name: string;
  kind: "docs" | "code";
  question: string;
  sentence: string;
  file_path: string;
  first: number;
  last: number;
  many_bytes: boolean;
  state: "found" | "missed";
  returned: Range[];
  lengths: Record<string, number>;
}

const short = (path: string) => path.replace(/^data\/raw\//, "").replace(/^vllm-0\.10\.1\//, "");

const percent = (part: number, whole: number) => `${Math.min(100, Math.max(0, (part / Math.max(whole, 1)) * 100))}%`;

/** One bar per file: where the results landed and where the fact is. */
export function FileMap({ fact }: { fact: FactView }) {
  const files = [...new Set([fact.file_path, ...fact.returned.map((range) => range.file_path)])];
  return (
    <ul className="grid gap-3">
      {files.map((file) => {
        const places = fact.returned.flatMap((range, i) => (range.file_path === file ? [{ ...range, place: i + 1 }] : []));
        const length = fact.lengths[file];
        return (
          <li key={file}>
            <div className="mb-1 flex flex-wrap justify-between gap-x-4 text-[14.5px]">
              <code className="min-w-0 font-mono text-[13px] break-all">{short(file)}</code>
              <span className="text-mute">
                {places.length === 0
                  ? "Never returned"
                  : `${places.length > 1 ? "Places" : "Place"} ${places.map((range) => range.place).join(", ")}`}
              </span>
            </div>
            <div className="relative h-4 overflow-hidden rounded-full bg-code">
              {length === undefined && <span className="absolute inset-x-3 text-[12px] leading-4 text-mute">This file does not exist</span>}
              {length !== undefined &&
                places.map((range) => (
                  <span
                    key={range.place}
                    data-range
                    className="absolute inset-y-0 rounded-full bg-mute/60"
                    style={{
                      left: percent(range.first_character_index, length),
                      width: percent(range.last_character_index - range.first_character_index, length),
                    }}
                  />
                ))}
              {length !== undefined && file === fact.file_path && (
                <span
                  role="img"
                  aria-label={`The fact is at ${fact.first} to ${fact.last} of ${length} characters`}
                  title="The fact"
                  className="absolute inset-y-0 bg-fact"
                  style={{ left: percent(fact.first, length), width: percent(fact.last - fact.first, length), minWidth: "6px" }}
                />
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/** All planted facts, missed ones first, each with its map. */
export function Facts({ check }: { check: Check }) {
  const facts = ((check.details?.facts ?? []) as unknown as FactView[]).toSorted(
    (a, b) => Number(a.state === "found") - Number(b.state === "found"),
  );
  const [open, setOpen] = useState(facts[0]?.name);
  if (facts.length === 0) return null;
  const found = facts.filter((fact) => fact.state === "found").length;
  return (
    <div>
      <h3 className="font-semibold">
        {found} of {count(facts.length, "hidden fact")} found
      </h3>
      <p className="mb-1 text-[14.5px] text-mute">
        Grey is what your project returned, <span className="text-fact-ink">yellow</span> is the fact.
      </p>
      <ul>
        {facts.map((fact) => {
          const shown = open === fact.name;
          return (
            <li key={fact.name}>
              <button
                type="button"
                aria-expanded={shown}
                onClick={() => setOpen(shown ? undefined : fact.name)}
                className="-mx-2 grid w-[calc(100%+1rem)] grid-cols-[30px_minmax(0,1fr)] gap-x-1 rounded-xl px-2 py-1.5 text-left hover:bg-selected sm:grid-cols-[30px_minmax(0,1fr)_auto]"
              >
                <StatusIcon status={fact.state === "found" ? "pass" : "fail"} />
                <span>{fact.name}</span>
                <span className="col-start-2 text-[14.5px] text-mute sm:col-start-3">
                  {fact.state === "found" ? "Found" : explain(fact)}
                </span>
              </button>
              {shown && (
                <div className="grid gap-3 pt-1 pb-4 sm:pl-[34px]">
                  <p>{fact.question}</p>
                  <pre className="overflow-x-auto rounded-xl bg-code px-4 py-3 font-mono text-[13px] whitespace-pre-wrap">{fact.sentence}</pre>
                  <FileMap fact={fact} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
