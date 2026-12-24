import { useEffect, useRef } from "react";
import { useSettings } from "../settings";

export type FactState = "open" | "found" | "missed";

const DOTS = 600;
const FRAME_MS = 60;
const GOLDEN = 2.39996;
const COLOURS = { dot: "--dot", open: "--fact", found: "--found", missed: "--bad" };

/** A slowly turning ball of dots: the corpus, with the planted facts as large dots. */
export function FactBall({ facts, paused = false }: { facts: FactState[]; paused?: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const turned = useRef(0);
  const { effects, shown } = useSettings();
  const states = facts.join();

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext("2d");
    if (!element || !context) return;
    const style = getComputedStyle(document.documentElement);
    const colour = (name: keyof typeof COLOURS) => style.getPropertyValue(COLOURS[name]) || "gray";
    const list = states ? (states.split(",") as FactState[]) : [];
    const gap = list.length ? Math.floor(DOTS / list.length) : 0;
    const dots = Array.from({ length: DOTS }, (_, i) => {
      const fact = gap && i % gap === gap >> 1 ? list[Math.floor(i / gap)] : undefined;
      return { y: 1 - (2 * (i + 0.5)) / DOTS, angle: i * GOLDEN, colour: colour(fact ?? "dot"), fact: fact !== undefined };
    }).sort((a, b) => Number(a.fact) - Number(b.fact));

    function draw() {
      if (!element || !context) return;
      const scale = Math.min(devicePixelRatio || 1, 2);
      const width = element.clientWidth;
      const height = element.clientHeight;
      if (element.width !== Math.round(width * scale) || element.height !== Math.round(height * scale)) {
        element.width = Math.round(width * scale);
        element.height = Math.round(height * scale);
      }
      context.setTransform(scale, 0, 0, scale, 0, 0);
      context.clearRect(0, 0, width, height);
      const size = Math.min(width, height) * 0.42;
      for (const dot of dots) {
        const ring = Math.sqrt(1 - dot.y * dot.y);
        const angle = dot.angle + turned.current;
        const near = (Math.sin(angle) * ring + 1) / 2;
        context.globalAlpha = dot.fact ? 0.6 + 0.4 * near : 0.16 + 0.55 * near;
        context.fillStyle = dot.colour;
        context.beginPath();
        context.arc(width / 2 + Math.cos(angle) * ring * size, height / 2 + dot.y * size, dot.fact ? 4.2 : 0.8 + near * 0.95, 0, 7);
        context.fill();
      }
    }

    draw();
    const still = paused || !effects || matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still) return;
    let last = 0;
    let request = requestAnimationFrame(function loop(now) {
      if (now - last >= FRAME_MS) {
        turned.current += last ? Math.min(now - last, 200) * 0.00004 : 0;
        last = now;
        draw();
      }
      request = requestAnimationFrame(loop);
    });
    return () => cancelAnimationFrame(request);
  }, [states, paused, effects, shown]);

  return <canvas ref={canvas} aria-hidden className="size-full" />;
}
