import type { Direction } from "../change";

const LOOKS: Record<Direction, { word: string; ink: string; path: string }> = {
  better: { word: "Better", ink: "text-found-ink", path: "M6 10V2M2.5 5.5 6 2l3.5 3.5" },
  worse: { word: "Worse", ink: "text-bad-ink", path: "M6 2v8M2.5 6.5 6 10l3.5-3.5" },
  same: { word: "Same", ink: "text-mute", path: "M2 6h8" },
};

/** An arrow and a word: up is always good, even where a smaller number is. */
export function ChangeMark({ direction }: { direction: Direction }) {
  const { word, ink, path } = LOOKS[direction];
  return (
    <span className={`inline-flex items-center gap-1.5 text-[14.5px] font-medium ${ink}`}>
      <svg viewBox="0 0 12 12" className="size-3 fill-none stroke-current stroke-2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d={path} />
      </svg>
      {word}
    </span>
  );
}
