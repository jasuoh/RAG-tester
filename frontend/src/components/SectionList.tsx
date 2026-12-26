import type { Check, Section } from "../api/client";
import { clock, count, SECTION_NAMES } from "../words";
import { type ShownStatus, StatusIcon } from "./StatusIcon";

export interface SectionItem {
  section: Section;
  status: ShownStatus;
  seconds?: number;
  note?: string;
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
        {items.map(({ section, status, seconds, note }) => {
          const look = `grid w-full grid-cols-[30px_1fr_auto] rounded-2xl px-3.5 py-2.5 text-left ${section === selected ? "bg-selected" : ""} ${status === "waiting" ? "text-mute" : ""}`;
          const content = (
            <>
              <StatusIcon status={status} />
              <span className="font-semibold">{SECTION_NAMES[section]}</span>
              <span className="self-center text-[14.5px] text-mute tabular-nums">{seconds === undefined ? "" : clock(seconds)}</span>
              {note && <span className="col-span-2 col-start-2 text-[14.5px] text-mute">{note}</span>}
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
