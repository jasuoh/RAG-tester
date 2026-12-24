import type { Check, Section } from "../api/client";
import { SECTION_NAMES } from "../words";
import { StatusIcon } from "./StatusIcon";
import { Panel } from "./ui";

/** What finished last, or everything a chosen section has found so far. */
export function Results({ checks, section, onLatest }: { checks: Check[]; section?: Section; onLatest: () => void }) {
  const shown = section ? checks.filter((check) => check.section === section) : checks.slice(-8);
  return (
    <Panel className="xl:flex xl:min-h-0 xl:flex-[2] xl:flex-col">
      <div className="mb-2.5 flex items-baseline justify-between gap-4">
        <h2 className="text-lg font-semibold">{section ? SECTION_NAMES[section] : "Latest results"}</h2>
        {section && (
          <button type="button" onClick={onLatest} className="text-mute underline underline-offset-3 hover:text-ink">
            Show latest
          </button>
        )}
      </div>
      <ul key={section} className={section ? "max-h-80 overflow-y-auto xl:max-h-none xl:min-h-0" : "xl:min-h-0 xl:overflow-hidden"}>
        {shown.toReversed().map((check) => (
          <li key={check.id} className="arrive grid grid-cols-[30px_1fr] py-1.5">
            <StatusIcon status={check.status} />
            <span>{check.title}</span>
          </li>
        ))}
      </ul>
      {shown.length === 0 && <p className="text-mute">Results appear here as soon as they are known.</p>}
    </Panel>
  );
}
