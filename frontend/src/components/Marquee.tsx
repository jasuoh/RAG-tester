import { type ReactNode, useLayoutEffect, useRef, useState } from "react";

/** In percent. The font could be narrower still, but not as readable. */
const NARROWEST = 60;
const WIDEST = 150;

interface Room {
  room: number;
  /** Width of the text in em, at the narrowest and the widest. */
  narrow: number;
  wide: number;
  largest: number;
  smallest: number;
}

/** Fills a line with a text: first by its width, and only then by its size. */
export function fit({ room, narrow, wide, largest, smallest }: Room): { size: number; stretch: number } {
  const size = Math.max(smallest, Math.min(largest, room / narrow));
  const part = Math.min(1, Math.max(0, (room / size - narrow) / (wide - narrow)));
  return { size, stretch: NARROWEST + part * (WIDEST - NARROWEST) };
}

/** Width of the text in em when the font is this wide. */
function measure(line: HTMLElement, stretch: number): number {
  const probe = document.createElement("span");
  probe.textContent = line.textContent;
  probe.style.cssText = `position:absolute;visibility:hidden;white-space:nowrap;font-size:100px;letter-spacing:-0.01em;font-stretch:${stretch}%`;
  line.append(probe);
  const width = probe.getBoundingClientRect().width / 100;
  probe.remove();
  return width;
}

/** The one headline of a page. Like on a theatre bill, its letters get wider or narrower to fill the line. */
export function Marquee({ children, largest = 168, className = "" }: { children: ReactNode; largest?: number; className?: string }) {
  const line = useRef<HTMLHeadingElement>(null);
  const [look, setLook] = useState<{ size: number; stretch: number }>();
  useLayoutEffect(() => {
    const element = line.current;
    if (!element) return;
    let gone = false;
    const update = () => {
      if (gone) return;
      // A little less than there is, because letters do not widen quite evenly.
      const room = element.clientWidth * 0.985;
      const narrow = measure(element, NARROWEST);
      if (!room || !narrow) return;
      const next = fit({ room, narrow, wide: measure(element, WIDEST), largest: Math.min(largest, innerWidth * 0.26), smallest: 34 });
      setLook((now) => (now && Math.abs(now.size - next.size) < 0.5 && Math.abs(now.stretch - next.stretch) < 0.5 ? now : next));
    };
    update();
    void document.fonts?.ready.then(update);
    if (typeof ResizeObserver !== "function") return () => void (gone = true);
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => {
      gone = true;
      observer.disconnect();
    };
  }, [children, largest]);
  return (
    <h1 ref={line} className={`marquee ${className}`} style={look && { fontSize: `${look.size}px`, fontStretch: `${look.stretch}%` }}>
      {children}
    </h1>
  );
}
