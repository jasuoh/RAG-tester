import type { Check, Section, Status } from "../api/client";
import { clock, count, SECTION_NAMES } from "../words";
import { type ShownStatus, StatusIcon } from "./StatusIcon";

export interface SectionItem {
  section: Section;
  status: ShownStatus;
  seconds?: number;
  note?: string;
  checks?: Check[];
}

const MARKS: Record<Status, string> = { pass: "bg-accent/55", fail: "bg-bad", warn: "bg-fact", manual: "bg-fact", skipped: "bg-mute/40" };

/** One small mark per check. The words next to them say the same. */
function Marks({ checks }: { checks: Check[] }) {
  return (
    <span aria-hidden className="col-span-2 col-start-2 mt-1.5 flex flex-wrap gap-1">
      {checks.map((check) => (
        <span key={check.id} title={check.title} className={`size-2 rounded-full ${MARKS[check.status]}`} />
      ))}
    </span>
  );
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
  /** Uses the whole height it is given. Without it the list stays in view while the page scrolls. */
  fill?: boolean;
}

export function SectionList({ items, selected, onSelect, fill }: Props) {
  return (
    <nav aria-label="Sections" className={`glass self-start p-3 ${fill ? "xl:h-full" : "lg:sticky lg:top-[88px]"}`}>
      <ol className={fill ? "xl:h-full xl:overflow-y-auto" : "lg:max-h-[calc(100dvh-130px)] lg:overflow-y-auto"}>
        {items.map(({ section, status, seconds, note, checks }) => {
          const look = `grid w-full grid-cols-[30px_1fr_auto] rounded-2xl px-3.5 py-2.5 text-left ${section === selected ? "bg-selected" : ""} ${status === "waiting" ? "text-mute" : ""}`;
          const content = (
            <>
              <StatusIcon status={status} />
              <span className="font-semibold">{SECTION_NAMES[section]}</span>
              <span className="self-center text-[14.5px] text-mute tabular-nums">{seconds === undefined ? "" : clock(seconds)}</span>
              {note && <span className="col-span-2 col-start-2 text-[14.5px] text-mute">{note}</span>}
              {checks && checks.length > 0 && <Marks checks={checks} />}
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
