import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { isActive, useRun, useRuns } from "../api/client";
import { Page, Problem } from "../components/ui";
import { Live } from "./Live";
import { Report } from "./Report";

/** Shows a rehearsal live while it runs and as a report afterwards. */
export function Run({ id }: { id: number }) {
  const run = useRun(id);
  const others = useRuns();
  const queries = useQueryClient();
  const refresh = useCallback(() => void queries.invalidateQueries(), [queries]);
  if (run.data) return isActive(run.data.state) ? <Live run={run.data} onEnd={refresh} /> : <Report run={run.data} resting={others.data?.some(({ state }) => isActive(state))} />;
  return (
    <Page title={run.error ? "Not found" : "Loading"}>{run.error ? <Problem>{run.error.message}</Problem> : null}</Page>
  );
}
