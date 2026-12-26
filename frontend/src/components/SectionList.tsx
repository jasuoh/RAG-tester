import type { CSSProperties } from "react";
import type { Check, Section } from "../api/client";
import { clock, count, SECTION_NAMES } from "../words";
import { type ShownStatus, StatusIcon } from "./StatusIcon";

export interface SectionItem {
  section: Section;
  status: ShownStatus;
  seconds?: number;
  note?: string;
  /** How much of the expected time has passed, from 0 to 1. */
  part?: number;
}

/** The worst result decides how a section looks. */
export function sectionStatus(checks: Check[]): ShownStatus {
  const order = ["fail", "skipped", "warn", "manual"] as const;
  const passed = checks.some((check) => check.status === "pass");
  const counted = checks.filter((check) => !(passed && check.status === "skipped" && check.mandatory === false));
  return order.find((status) => counted.some((check) => check.status === status)) ?? "pass";
}

export function sectionNote(checks: Check[]): string {
  const problems = checks.filter((check) => check.status === "fail" || check.status === "warn");
  if (problems.length === 1) return problems[0]!.title;
  if (problems.length > 1) return count(problems.length, "problem");
  if (checks.every((check) => check.status === "skipped")) return "Not run";
  return `${count(checks.filter((check) => check.status === "pass").length, "check")} passed`;
}

interface Props {
  items: SectionItem[];
  selected?: Section;
  onSelect?: (section: Section) => void;
  /** Shows how far each section is. */
  live?: boolean;
}

/** The sections from left to right, like the cues of a show. In a live run each has a bar that fills. */
export function SectionList({ items, selected, onSelect, live }: Props) {
  return (
    <nav aria-label="Sections">
      <ol className="grid grid-cols-2 gap-x-1.5 gap-y-3 sm:grid-cols-3 xl:grid-cols-[repeat(var(--cues),minmax(0,1fr))]" style={{ "--cues": items.length } as CSSProperties}>
        {items.map(({ section, status, seconds, note, part }) => {
          const look = `flex h-full w-full flex-col rounded-lg px-2.5 pt-2.5 pb-3 text-left ${section === selected ? "bg-selected" : ""} ${status === "waiting" ? "text-mute" : ""}`;
          const done = status !== "running" && status !== "waiting";
          const content = (
            <>
              {live && <span className="meter mb-3 block h-1.5 w-full" aria-hidden>
                <span className="meter-fill block transition-[width] duration-1000 ease-linear" style={{ width: `${done ? 100 : Math.min(97, (part ?? 0) * 100)}%`, minWidth: status === "waiting" ? 0 : undefined }} />
              </span>}
              <span className="flex w-full items-start justify-between gap-2">
                <StatusIcon status={status} />
                <span className="text-[14.5px] text-mute tabular-nums">{seconds === undefined ? "" : clock(seconds)}</span>
              </span>
              <span className="mt-1.5 leading-tight font-semibold">{SECTION_NAMES[section]}</span>
              {note && <span className="mt-1 line-clamp-2 text-[14.5px] leading-snug text-mute">{note}</span>}
            </>
          );
          return (
            <li key={section}>
              {onSelect && status !== "waiting" ? (
                <button type="button" className={`${look} hover:bg-selected`} aria-current={section === selected} onClick={() => onSelect(section)}>
                  {content}
                </button>
              ) : (
                <div className={look}>{content}</div>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
