import { type ReactNode, useId } from "react";
import { type Form, type StartRun, useStartTry, useTry } from "../api/client";
import { CommandBox } from "./CommandBox";
import { StatusIcon } from "./StatusIcon";
import { Button, Problem } from "./ui";

export type Bonus = NonNullable<StartRun["bonus"]>;

export const NO_BONUS: Bonus = {
  index_args: "",
  semantic: { search_args: "" },
  hybrid: { search_args: "" },
  incremental: { enabled: false },
  caching: { enabled: false },
  http: { command: "", search_path: "/search", answer_path: "/answer", query_field: "query", k_field: "k" },
};

const KEY = "rag-tester-bonus";

/** The commands used last time on this PC. */
export function savedBonus(): Bonus {
  try {
    return { ...NO_BONUS, ...(JSON.parse(localStorage.getItem(KEY) ?? "{}") as Bonus) };
  } catch {
    return NO_BONUS;
  }
}

export const saveBonus = (bonus: Bonus) => localStorage.setItem(KEY, JSON.stringify(bonus));

interface FieldProps {
  label: string;
  value: string;
  placeholder?: string;
  onChange: (value: string) => void;
}

function Field({ label, value, placeholder, onChange }: FieldProps) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-[14.5px] text-mute">
        {label}
      </label>
      <input
        id={id}
        value={value}
        placeholder={placeholder}
        spellCheck={false}
        autoComplete="off"
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-xl bg-code px-3 py-2 font-mono text-[13px] leading-6 text-ink placeholder:text-mute"
      />
    </div>
  );
}

function Switch({ label, text, on, onChange }: { label: string; text: string; on: boolean; onChange: (on: boolean) => void }) {
  return (
    <label className="grid cursor-pointer grid-cols-[30px_1fr]">
      <input type="checkbox" aria-label={label} checked={on} onChange={(event) => onChange(event.target.checked)} className="mt-1 size-[17px] accent-fact" />
      <span className="font-medium">{label}</span>
      <span className="col-start-2 text-[14.5px] text-mute">{text}</span>
    </label>
  );
}

/** One command with a button that runs it once. */
function Tryable({ form, name, bonus, ready, children }: { form: Form; name: string; bonus: Bonus; ready: boolean; children: ReactNode }) {
  const start = useStartTry();
  const tried = useTry(start.data?.id);
  const result = tried.data?.result;
  const busy = start.isPending || (start.data !== undefined && !result && !tried.error);
  return (
    <div className="grid gap-3">
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
        {children}
        <Button quiet disabled={!ready || busy} onClick={() => start.mutate({ bonus, form })} aria-label={`Try ${name}`}>
          {busy ? "Trying" : "Try it"}
        </Button>
      </div>
      <div aria-live="polite" className="empty:hidden">
        {busy && <p className="text-mute">Installing and indexing a small part of the corpus first. This can take some minutes.</p>}
        {(start.error ?? tried.error) && <Problem>{(start.error ?? tried.error)!.message}</Problem>}
        {!busy && result && (
          <div className="grid gap-2">
            <p className="grid grid-cols-[30px_1fr]">
              <StatusIcon status={result.ok ? "pass" : "fail"} />
              <span>{result.ok ? "The command works" : result.problem}</span>
            </p>
            {(result.command?.length ?? 0) > 0 && <CommandBox command={result.command!} output={result.output ?? ""} />}
          </div>
        )}
      </div>
    </div>
  );
}

/** Asks for the student's own bonus commands. The subject names none. */
export function BonusForm({ bonus, onChange }: { bonus: Bonus; onChange: (bonus: Bonus) => void }) {
  const http = { ...NO_BONUS.http!, ...bonus.http };
  const setHttp = (change: Partial<typeof http>) => onChange({ ...bonus, http: { ...http, ...change } });
  const semantic = bonus.semantic?.search_args ?? "";
  const hybrid = bonus.hybrid?.search_args ?? "";
  return (
    <div className="grid gap-6">
      <Tryable form="semantic" name="semantic search" bonus={bonus} ready={semantic.trim() !== ""}>
        <Field label="Semantic search arguments" placeholder="For example --method semantic" value={semantic} onChange={(search_args) => onChange({ ...bonus, semantic: { search_args } })} />
      </Tryable>
      <Tryable form="hybrid" name="hybrid search" bonus={bonus} ready={hybrid.trim() !== ""}>
        <Field label="Hybrid search arguments" placeholder="For example --method hybrid" value={hybrid} onChange={(search_args) => onChange({ ...bonus, hybrid: { search_args } })} />
      </Tryable>
      <div className="grid gap-3">
        <Tryable form="http" name="HTTP API" bonus={bonus} ready={(http.command ?? "").trim() !== ""}>
          <Field label="HTTP API command" placeholder="For example serve --port {port}" value={http.command ?? ""} onChange={(command) => setHttp({ command })} />
        </Tryable>
        {http.command && (
          <div className="grid gap-3 sm:grid-cols-4">
            <Field label="Search path" value={http.search_path ?? ""} onChange={(search_path) => setHttp({ search_path })} />
            <Field label="Answer path" value={http.answer_path ?? ""} onChange={(answer_path) => setHttp({ answer_path })} />
            <Field label="Question field" value={http.query_field ?? ""} onChange={(query_field) => setHttp({ query_field })} />
            <Field label="k field" value={http.k_field ?? ""} onChange={(k_field) => setHttp({ k_field })} />
          </div>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Switch label="Incremental indexing" text="index only handles changed files" on={bonus.incremental?.enabled ?? false} onChange={(enabled) => onChange({ ...bonus, incremental: { enabled } })} />
        <Switch label="Caching" text="Repeated questions are faster" on={bonus.caching?.enabled ?? false} onChange={(enabled) => onChange({ ...bonus, caching: { enabled } })} />
      </div>
      <Field label="Extra index arguments, if bonuses need any" value={bonus.index_args ?? ""} onChange={(index_args) => onChange({ ...bonus, index_args })} />
    </div>
  );
}
