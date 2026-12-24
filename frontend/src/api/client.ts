import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Project = Schemas["ProjectView"];
export type RunSummary = Omit<Schemas["RunWithNumbers"], "numbers">;
export type RunWithNumbers = Schemas["RunWithNumbers"];
export type RunView = Schemas["RunView"];
export type StartRun = Schemas["StartRun"];
export type Check = Schemas["CheckResult"];
export type Section = Schemas["Section"];
export type Status = Schemas["Status"];
export type RunState = Schemas["RunState"];
export type Verdict = Schemas["Verdict"];

export const isActive = (state: RunState) => state === "queued" || state === "running";

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined || body instanceof Blob ? {} : { "Content-Type": "application/json" },
      body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
    });
  } catch {
    throw new Error("The tester does not answer. Is make run still running?");
  }
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === "string" ? detail : `The tester answered with error ${response.status}.`);
  }
  return data as T;
}

export const useProject = () =>
  useQuery({ queryKey: ["project"], queryFn: () => call<Project>("/project"), refetchInterval: 15_000 });

export const useRuns = () => useQuery({ queryKey: ["runs"], queryFn: () => call<RunWithNumbers[]>("/runs") });

export const useRun = (id: number) =>
  useQuery({ queryKey: ["run", id], queryFn: () => call<RunView>(`/runs/${id}`), enabled: id > 0 });

export const useStart = () => {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<StartRun>) => call<{ id: number }>("/runs", "POST", body),
    onSettled: () => queries.invalidateQueries(),
  });
};

export const useCancel = (id: number) =>
  useMutation({ mutationFn: () => call<null>(`/runs/${id}/cancel`, "POST") });

export const useContinue = (id: number) => {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: () => call<null>(`/runs/${id}/continue`, "POST"),
    onSuccess: () => queries.invalidateQueries(),
  });
};

export type Form = Schemas["StartTry"]["form"];

export const useTry = (id: number | undefined) =>
  useQuery({
    queryKey: ["try", id],
    queryFn: () => call<Schemas["TryView"]>(`/try/${id}`),
    enabled: id !== undefined,
    refetchInterval: ({ state }) => (state.data?.state === "finished" ? false : 1000),
  });

export const useStartTry = () =>
  useMutation({ mutationFn: (body: Schemas["StartTry"]) => call<{ id: number }>("/try", "POST", body) });

export type Comparison = Schemas["Comparison"];

export const useCompare = (a: number, b: number) =>
  useQuery({ queryKey: ["compare", a, b], queryFn: () => call<Comparison>(`/compare?a=${a}&b=${b}`) });

/** Sends files one after the other. Returns the problems, if there were any. */
export const useUpload = () => {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: async (files: File[]) => {
      const problems: string[] = [];
      for (const file of files) {
        const path = `/data/${encodeURIComponent(file.name)}`;
        await call(path, "PUT", file).catch((error: Error) => problems.push(`${file.name}: ${error.message}`));
      }
      return problems;
    },
    onSettled: () => queries.invalidateQueries({ queryKey: ["project"] }),
  });
};
