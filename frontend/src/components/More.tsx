import type { ReactNode } from "react";

interface Props {
  title: string;
  /** What is set or found, so that nobody has to open it to know. */
  note?: ReactNode;
  open?: boolean;
  children: ReactNode;
}

/** A line that unfolds. What is inside keeps its state while it is closed. */
export function More({ title, note, open, children }: Props) {
  return (
    <details open={open} className="group border-b border-line last:border-0">
      <summary className="-mx-3 flex cursor-pointer list-none items-center gap-3 rounded-lg px-3 py-3.5 hover:bg-selected [&::-webkit-details-marker]:hidden">
        <span className="font-semibold">{title}</span>
        <span className="ml-auto text-right text-mute">{note}</span>
        <svg viewBox="0 0 12 12" className="size-3 shrink-0 fill-none stroke-mute stroke-2 transition-[rotate] duration-160 group-open:rotate-180" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M2 4l4 4 4-4" />
        </svg>
      </summary>
      <div className="pt-2 pb-5">{children}</div>
    </details>
  );
}
