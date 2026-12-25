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
  // Somebody who scrolled up or sideways is reading, so nothing may move under their eyes.
  const [held, setHeld] = useState<{ command: string[] | null; output: string }>();
  const { command, output } = held ?? { command: newest, output: arriving };
  const box = useRef<HTMLPreElement>(null);
  const line = useRef<HTMLElement>(null);
  const shown = command ? shellCommand(command) : "";
  useEffect(() => {
    if (line.current) line.current.scrollLeft = 0;
    if (box.current) box.current.scrollLeft = 0;
  }, [shown]);
  useEffect(() => {
    // The last lines say how it ended.
    if (box.current && !held) box.current.scrollTop = box.current.scrollHeight;
  }, [output, held]);

  function scrolled() {
    if (!live) return;
    const above = box.current ? box.current.scrollHeight - box.current.scrollTop - box.current.clientHeight : 0;
    const sideways = Math.max(line.current?.scrollLeft ?? 0, box.current?.scrollLeft ?? 0);
    if (above < 24 && sideways < 4) setHeld(undefined);
    else if (!held) setHeld({ command, output });
  }

  function backToLive() {
    if (line.current) line.current.scrollLeft = 0;
    if (box.current) box.current.scrollLeft = 0;
    setHeld(undefined);
  }

  async function copy() {
    if (!command) return;
    await navigator.clipboard.writeText(shown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className={`overflow-hidden rounded-2xl bg-code font-mono text-[13px] leading-[1.7] ${tall ? "flex min-h-0 flex-1 flex-col" : ""}`}>
      {command && (
        <div className="flex items-start gap-3 px-4 pt-3.5 pb-1 last:pb-3.5">
          <div className="min-w-0 flex-1 rounded-md outline-offset-4 has-focus-visible:outline-2 has-focus-visible:outline-accent">
            <code
              ref={line}
              onScroll={scrolled}
              tabIndex={0}
              role="group"
              aria-label="Command"
              className="block overflow-x-auto pt-0.5 pr-8 whitespace-nowrap outline-none [scrollbar-width:none] mask-[linear-gradient(to_left,transparent,#000_2rem)]"
            >
              {shown}
            </code>
          </div>
          {held && (
            <button type="button" onClick={backToLive} aria-label="Back to live" className="shrink-0 rounded-full bg-button text-button-ink px-3 py-1 font-sans font-semibold">
              Live
            </button>
          )}
          <button type="button" onClick={() => void copy()} className="min-w-[72px] shrink-0 rounded-full bg-selected px-3 py-1 font-sans font-semibold" aria-label={copied ? "Copied" : "Copy command"}>
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      )}
      {!commandOnly && <pre ref={box} onScroll={scrolled} tabIndex={0} aria-label="Output" className={`overflow-auto px-4 pt-1 pb-4 -outline-offset-2 whitespace-pre text-mute [scrollbar-width:thin] ${tall ? "max-h-72 xl:max-h-none xl:min-h-0 xl:flex-1 xl:basis-0" : "max-h-72"}`}>
        {settled(output) || (live ? "Waiting for output" : "No output")}
      </pre>}
    </div>
  );
}
