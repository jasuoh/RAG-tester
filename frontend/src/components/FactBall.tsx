import { useEffect, useRef } from "react";
import { useSettings } from "../settings";

export type FactState = "open" | "found" | "missed";

const FRAME_MS = 60;
/** Smooth while somebody plays with it, slow and cheap otherwise. */
const TOUCHED_FRAME_MS = 16;
const REACH = 90;
/** Light that a polished ball catches at its rim. */
const RIM = ["#c4aef0", "#e6b4d2", "#a5dcd2", "#cfe0b8"];
const GOLDEN = 2.39996;
const COLOURS = { dot: "--dot", open: "--fact", found: "--found", missed: "--bad" };

/** A slowly turning ball of dots: the corpus, with the planted facts as large dots.
 * The mouse tilts and spins it, and dots near the mouse step aside. */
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
    const total = Math.min(element.clientWidth, element.clientHeight) > 400 ? 1700 : 800;
    const gap = list.length ? Math.floor(total / list.length) : 0;
    const dots = Array.from({ length: total }, (_, i) => {
      const fact = gap && i % gap === gap >> 1 ? list[Math.floor(i / gap)] : undefined;
      return { y: 1 - (2 * (i + 0.5)) / total, angle: i * GOLDEN, colour: colour(fact ?? "dot"), fact: fact !== undefined };
    }).sort((a, b) => Number(a.fact) - Number(b.fact));

    let mouse: { x: number; y: number } | undefined;
    let push = 0;
    let spin = 0;
    let tilt = 0;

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
      const size = Math.min(width * 0.47, height * 0.47, 270);
      const grow = Math.min(1.5, Math.max(0.75, size / 110));
      const cos = Math.cos(tilt);
      const sin = Math.sin(tilt);
      for (const dot of dots) {
        const ring = Math.sqrt(1 - dot.y * dot.y);
        const angle = dot.angle + turned.current;
        const depth = Math.sin(angle) * ring;
        const near = (dot.y * sin + depth * cos + 1) / 2;
        let x = width / 2 + Math.cos(angle) * ring * size;
        let y = height / 2 + (dot.y * cos - depth * sin) * size;
        let closeness = 0;
        if (mouse && push > 0.01) {
          const away = Math.hypot(x - mouse.x, y - mouse.y) || 1;
          closeness = Math.max(0, 1 - away / REACH) * push * near;
          const step = closeness * closeness * 34;
          x += ((x - mouse.x) / away) * step;
          y += ((y - mouse.y) / away) * step;
        }
        context.globalAlpha = Math.min(1, (dot.fact ? 0.6 + 0.4 * near : 0.2 + 0.6 * near) + closeness * 0.5);
        const rim = !dot.fact && Math.hypot(x - width / 2, y - height / 2) > size * 0.95;
        context.fillStyle = rim ? RIM[Math.floor((Math.atan2(y - height / 2, x - width / 2) / Math.PI + 1) * 4) % 4]! : dot.colour;
        context.beginPath();
        context.arc(x, y, grow * (dot.fact ? 4.2 : 0.7 + near * 0.9) * (1 + closeness * 0.7), 0, 7);
        context.fill();
      }
    }

    draw();
    const still = paused || !effects || matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still) return;
    let inside = false;
    const move = (event: PointerEvent) => {
      const box = element.getBoundingClientRect();
      mouse = { x: event.clientX - box.left, y: event.clientY - box.top };
      inside = true;
      spin = Math.max(-0.05, Math.min(0.05, spin - event.movementX * 0.0006));
    };
    const leave = () => {
      inside = false;
    };
    element.addEventListener("pointermove", move);
    element.addEventListener("pointerleave", leave);

    let last = 0;
    let request = requestAnimationFrame(function loop(now) {
      const moving = inside || push > 0.01 || Math.abs(spin) > 0.0002;
      if (now - last >= (moving ? TOUCHED_FRAME_MS - 2 : FRAME_MS)) {
        const passed = last ? Math.min(now - last, 200) : 0;
        const ease = 1 - Math.exp(-passed / 160);
        const wanted = inside && mouse ? (mouse.y / element.clientHeight - 0.5) * 0.9 : 0;
        push += ((inside ? 1 : 0) - push) * ease;
        tilt += (wanted - tilt) * ease;
        turned.current += passed * 0.00004 + spin * (passed / 16);
        spin *= Math.exp(-passed / 700);
        last = now;
        draw();
      }
      request = requestAnimationFrame(loop);
    });
    return () => {
      cancelAnimationFrame(request);
      element.removeEventListener("pointermove", move);
      element.removeEventListener("pointerleave", leave);
    };
  }, [states, paused, effects, shown]);

  return <canvas ref={canvas} aria-hidden className="size-full" />;
}
