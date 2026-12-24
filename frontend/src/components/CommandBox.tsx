import { useEffect, useRef, useState } from "react";

/** Quotes a command so that it can be pasted into a terminal. */
export function shellCommand(command: string[]): string {
  return command
    .map((part) => (/^[\w@%+=:,./-]+$/.test(part) ? part : `'${part.replaceAll("'", `'\\''`)}'`))
    .join(" ");
}

interface Props {
  command: string[] | null;
  output: string;
  live?: boolean;
}

export function CommandBox({ command, output, live }: Props) {
  const [copied, setCopied] = useState(false);
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => {
    // The last lines say how it ended.
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [output]);

  async function copy() {
    if (!command) return;
    await navigator.clipboard.writeText(shellCommand(command));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="overflow-hidden rounded-2xl bg-code font-mono text-[13px] leading-[1.7]">
      {command && (
        <div className="flex items-start gap-3 px-4 pt-3.5 pb-1">
          <code className="min-w-0 flex-1 pt-0.5 break-words">{shellCommand(command)}</code>
          <button type="button" onClick={() => void copy()} className="rounded-full bg-selected px-3 py-1 font-sans font-semibold" aria-label={copied ? "Copied" : "Copy command"}>
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      )}
      <pre ref={box} tabIndex={0} aria-label="Output" className="max-h-72 overflow-auto px-4 pt-1 pb-4 break-words whitespace-pre-wrap text-mute">
        {output || (live ? "Waiting for output" : "No output")}
      </pre>
    </div>
  );
}
