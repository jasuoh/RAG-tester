import { useState } from "react";
import type { Check } from "../api/client";
import { shortPath } from "../words";
import { StatusIcon } from "./StatusIcon";

type Grade = "bad" | "weak" | "good";

interface AnswerView {
  kind: "planted" | "public" | "open";
  question: string;
  answer: string;
  reference: string;
  grade: Grade;
  reason: string;
  sources: { file_path: string; first_character_index: number; last_character_index: number }[];
}

const GRADES = { bad: { name: "Bad", status: "fail" }, weak: { name: "Weak", status: "warn" }, good: { name: "Good", status: "pass" } } as const;
const ORDER: Grade[] = ["bad", "weak", "good"];
const KINDS = { planted: "Made-up fact", public: "42's public question", open: "Wikipedia question" };

function AnswerCard({ item }: { item: AnswerView }) {
  return (
    <div className="grid gap-3 pt-1 pb-5 sm:pl-[34px]">
      <p>{item.reason}</p>
      <blockquote className="max-h-80 overflow-auto rounded-xl bg-code px-4 py-3 break-words whitespace-pre-wrap" tabIndex={0} aria-label="Answer">
        {item.answer.trim() || <span className="text-mute">(no text)</span>}
      </blockquote>
      <dl className="grid gap-x-5 gap-y-1.5 sm:grid-cols-[90px_1fr]">
        <dt className="text-mute">Expected</dt>
        <dd className="min-w-0 break-words">{item.reference}</dd>
        <dt className="text-mute">Sources</dt>
        <dd className="grid min-w-0 gap-1 font-mono text-[13px] leading-6 break-all">
          {item.sources.length === 0 && "None"}
          {item.sources.map((source, i) => (
            <span key={i}>{`${shortPath(source.file_path)} [${source.first_character_index}:${source.last_character_index}]`}</span>
          ))}
        </dd>
      </dl>
    </div>
  );
}

/** Generated answers, the worst first. */
export function Answers({ check }: { check: Check }) {
  const items = ((check.details?.answers ?? []) as unknown as AnswerView[]).toSorted((a, b) => ORDER.indexOf(a.grade) - ORDER.indexOf(b.grade));
  const [open, setOpen] = useState<number | undefined>(0);
  if (items.length === 0) return null;
  return (
    <ul>
      {items.map((item, i) => (
        <li key={i}>
          <button
            type="button"
            aria-expanded={open === i}
            onClick={() => setOpen(open === i ? undefined : i)}
            className="-mx-2 grid w-[calc(100%+1rem)] grid-cols-[30px_minmax(0,1fr)_auto] gap-x-1 rounded-xl px-2 py-1.5 text-left hover:bg-selected"
          >
            <StatusIcon status={GRADES[item.grade].status} label={GRADES[item.grade].name} />
            <span>{item.question}</span>
            <span className="pl-3 text-[14.5px] text-mute">{GRADES[item.grade].name}</span>
            <span className="col-start-2 text-[14.5px] text-mute">{KINDS[item.kind]}</span>
          </button>
          {open === i && <AnswerCard item={item} />}
        </li>
      ))}
    </ul>
  );
}
