import { useEffect, useReducer } from "react";
import type { FactState } from "../components/Spotlight";
import type { Check, RunState, Verdict } from "./client";

const OUTPUT_CHARS = 6000;
const RETRY_MS = 1500;
const KINDS = ["state", "section", "check", "output", "timing", "progress"] as const;

export interface LiveSection {
  state: string;
  startedAt: number;
  finishedAt?: number;
}

export interface LiveRun {
  state: RunState;
  verdict: Verdict | null;
  reason: string | null;
  sections: Record<string, LiveSection>;
  checks: Check[];
  command: string[] | null;
  output: string;
  timing: boolean;
  facts: FactState[];
  ended: boolean;
}

const START: LiveRun = {
  state: "queued",
  verdict: null,
  reason: null,
  sections: {},
  checks: [],
  command: null,
  output: "",
  timing: false,
  facts: [],
  ended: false,
};

interface Message {
  kind: string;
  data: Record<string, unknown>;
}

function reduce(run: LiveRun, { kind, data }: Message): LiveRun {
  switch (kind) {
    case "state":
      return { ...run, ...(data as Pick<LiveRun, "state" | "verdict" | "reason">) };
    case "section": {
      const { section, state, at } = data as { section: string; state: string; at: number };
      const begins = state === "running";
      const startedAt = begins ? at : (run.sections[section]?.startedAt ?? at);
      return {
        ...run,
        sections: { ...run.sections, [section]: { state, startedAt, finishedAt: begins ? undefined : at } },
        // A continued rehearsal repeats the section it was in.
        checks: begins ? run.checks.filter((check) => check.section !== section) : run.checks,
      };
    }
    case "check":
      return { ...run, checks: [...run.checks, data as unknown as Check] };
    case "output":
      return Array.isArray(data.command)
        ? { ...run, command: data.command as string[], output: "" }
        : { ...run, output: (run.output + String(data.text)).slice(-OUTPUT_CHARS) };
    case "timing":
      return { ...run, timing: data.active === true };
    case "progress":
      return Array.isArray(data.facts) ? { ...run, facts: data.facts as FactState[] } : run;
    case "end":
      return { ...run, timing: false, ended: true };
    default:
      return run;
  }
}

/** Follows a rehearsal live, also through restarts of the server. */
export function useRunEvents(id: number): LiveRun {
  const [run, dispatch] = useReducer(reduce, START);
  useEffect(() => {
    let source: EventSource;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let seen = 0;
    const open = () => {
      source = new EventSource(`/api/runs/${id}/events?after=${seen}`);
      for (const kind of KINDS) {
        source.addEventListener(kind, (event) => {
          seen = Number(event.lastEventId) || seen;
          dispatch({ kind, data: JSON.parse(event.data as string) as Record<string, unknown> });
        });
      }
      source.addEventListener("end", () => {
        source.close();
        dispatch({ kind: "end", data: {} });
      });
      source.onerror = () => {
        // The browser retries dropped connections itself, but gives up on refused ones.
        if (source.readyState === EventSource.CLOSED) timer = setTimeout(open, RETRY_MS);
      };
    };
    open();
    return () => {
      source.close();
      clearTimeout(timer);
    };
  }, [id]);
  return run;
}
