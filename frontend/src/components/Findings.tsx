import type { Check } from "../api/client";
import { CommandBox } from "./CommandBox";

interface Finding {
  problem: string;
  times: number;
  command: string[];
  output: string;
  input: { kind: "argument" | "dataset" | "corpus"; name: string; content_base64: string };
}

const SHOWN = 2000;

function readable(base64: string): string {
  const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
  if (bytes.length === 0) return "An empty file";
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    if (!text.includes("\0")) return text.length > SHOWN ? `${text.slice(0, SHOWN)}\n(${text.length} characters)` : text;
  } catch {
    // Shown as binary below.
  }
  const start = Array.from(bytes.slice(0, 32), (byte) => byte.toString(16).padStart(2, "0")).join(" ");
  return `${bytes.length} bytes that are not text, starting with ${start}`;
}

/** Each different crash with the input that caused it. */
export function Findings({ check }: { check: Check }) {
  const findings = (check.details?.findings ?? []) as unknown as Finding[];
  return findings.map((finding) => (
    <section key={finding.problem} className="grid gap-2">
      <div className="flex flex-wrap justify-between gap-x-4">
        <h3 className="font-semibold">{finding.problem}</h3>
        <span className="text-mute">{finding.times === 1 ? "Happened once" : finding.times === 2 ? "Happened twice" : `Happened ${finding.times} times`}</span>
      </div>
      {finding.input.kind !== "argument" && (
        <div>
          <p className="text-[14.5px] text-mute">{finding.input.name ? `With this file in the corpus: ${finding.input.name}` : "With this dataset file"}</p>
          <pre tabIndex={0} aria-label="Input" className="max-h-48 overflow-auto rounded-xl bg-code px-4 py-3 font-mono text-[13px] break-all whitespace-pre-wrap">
            {readable(finding.input.content_base64)}
          </pre>
        </div>
      )}
      <CommandBox command={finding.command} output={finding.output} />
    </section>
  ));
}
