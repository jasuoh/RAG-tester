import { useEffect, useRef, useState } from "react";

/** Quotes a command so that it can be pasted into a terminal. */
export function shellCommand(command: string[]): string {
  return command
    .map((part) => (/^[\w@%+=:,./-]+$/.test(part) ? part : `'${part.replaceAll("'", `'\\''`)}'`))
    .join(" ");
}

/** Leaves out what a terminal would have overwritten, such as old progress bars. */
export const settled = (output: string) =>
  output
    .replaceAll("\r\n", "\n")
    .split("\n")
    .map((line) => line.slice(line.lastIndexOf("\r", line.length - 2) + 1))
    .join("\n");

interface Props {
  command: string[] | null;
  output: string;
  live?: boolean;
  /** Take all the height there is. */
  tall?: boolean;
  /** Leaves out what it prints. */
  commandOnly?: boolean;
}

export function CommandBox({ command: newest, output: arriving, live, tall, commandOnly }: Props) {
  const [copied, setCopied] = useState(false);
  // Somebody who scrolled up is reading, so nothing may move under their eyes.
  const [held, setHeld] = useState<{ command: string[] | null; output: string }>();
  const { command, output } = held ?? { command: newest, output: arriving };
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => {
    // The last lines say how it ended.
    if (box.current && !held) box.current.scrollTop = box.current.scrollHeight;
  }, [output, held]);

  function scrolled() {
    if (!box.current || !live) return;
    const { scrollTop, scrollHeight, clientHeight } = box.current;
    if (scrollHeight - scrollTop - clientHeight < 24) setHeld(undefined);
    else if (!held) setHeld({ command, output });
  }

  async function copy() {
    if (!command) return;
    await navigator.clipboard.writeText(shellCommand(command));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className={`overflow-hidden rounded-2xl bg-code font-mono text-[13px] leading-[1.7] ${tall ? "flex min-h-0 flex-1 flex-col" : ""}`}>
      {command && (
        <div className="flex items-start gap-3 px-4 pt-3.5 pb-1 last:pb-3.5">
          <code
            tabIndex={0}
            role="group"
            aria-label="Command"
            className="min-w-0 flex-1 overflow-x-auto pt-0.5 pr-8 whitespace-nowrap [scrollbar-width:none] mask-[linear-gradient(to_left,transparent,#000_2rem)]"
          >
            {shellCommand(command)}
          </code>
          {held && (
            <button type="button" onClick={() => setHeld(undefined)} className="rounded-full bg-button text-button-ink px-3 py-1 font-sans font-semibold">
              Back to live
            </button>
          )}
          <button type="button" onClick={() => void copy()} className="rounded-full bg-selected px-3 py-1 font-sans font-semibold" aria-label={copied ? "Copied" : "Copy command"}>
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      )}
      {!commandOnly && <pre ref={box} onScroll={scrolled} tabIndex={0} aria-label="Output" className={`overflow-auto px-4 pt-1 pb-4 whitespace-pre text-mute [scrollbar-width:thin] ${tall ? "max-h-72 xl:max-h-none xl:min-h-0 xl:flex-1 xl:basis-0" : "max-h-72"}`}>
        {settled(output) || (live ? "Waiting for output" : "No output")}
      </pre>}
    </div>
  );
}
