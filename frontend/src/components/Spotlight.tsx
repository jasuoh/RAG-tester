import { useEffect, useRef } from "react";
import type { Status } from "../api/client";
import { useSettings } from "../settings";

export type FactState = "open" | "found" | "missed";

const FACTS: Record<FactState, string> = { open: "--fact", found: "--found", missed: "--bad" };
const GOLDEN = 0.618034;
/** How long the light takes to open, and for the way to a new place. */
const OPEN_MS = 900;
const FOLLOW_MS = 260;
/** Without anybody touching it, half the pictures are enough. */
const SWEEP_FRAME_MS = 32;
/** The colour of a result fades back to white. */
const TINT_MS = 1600;
/** Many checks can finish at once, so the light stays at least this long. */
const STAY_MS = 500;

const FILE = { width: 58, gap: 18, line: 6 };

interface Pulse {
  count: number;
  status?: Status;
}

interface Props {
  facts: FactState[];
  paused?: boolean;
  /** Wanders over the wall until somebody takes the light. */
  sweep?: boolean;
  /** Lights the whole wall. */
  lit?: boolean;
  pulse?: Pulse;
}

/** Always the same numbers, so that the wall looks the same on every visit. */
function numbers(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state * 1664525 + 1013904223) % 4294967296;
    return state / 4294967296;
  };
}

/** A picture of the corpus: files side by side, each a column of lines like a small map of code. */
function paintWall(width: number, height: number, scale: number, colour: string): HTMLCanvasElement {
  const wall = document.createElement("canvas");
  wall.width = Math.round(width * scale);
  wall.height = Math.round(height * scale);
  const pen = wall.getContext("2d");
  if (!pen) return wall;
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.fillStyle = colour;
  const random = numbers(42);
  for (let left = 0; left < width; left += FILE.width + FILE.gap) {
    let rest = Math.floor(random() * 30);
    let indent = 0;
    for (let top = 0; top < height; top += FILE.line) {
      if (rest-- <= 0) {
        // Between two files.
        rest = 8 + Math.floor(random() * 34);
        indent = 0;
        top += FILE.line;
        continue;
      }
      if (random() < 0.13) continue;
      indent = Math.min(3, Math.max(0, indent + Math.floor(random() * 3) - 1));
      let x = indent * 6;
      const end = x + 10 + random() * (FILE.width - x - 10);
      while (x < end) {
        const word = Math.min(3 + random() * 13, end - x);
        pen.fillRect(left + x, top, word, 2);
        x += word + 3;
      }
    }
  }
  return wall;
}

/** The corpus as a dark wall of code, and a light that searches it. Large lines are the
 * planted facts. The light follows the mouse, and every finished check sends it on, in red
 * or amber if there is something to look at. */
export function Spotlight({ facts, paused = false, sweep = false, lit = false, pulse }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { effects, shown } = useSettings();
  const states = facts.join();
  // Kept outside of the drawing, so that the light does not jump when something changes.
  const light = useRef({ x: 0.7, y: 0.3, open: 0, all: 0 });
  const target = useRef({ x: 0.7, y: 0.3 });
  const tint = useRef({ start: -TINT_MS, name: "" });
  const seen = useRef(pulse?.count ?? 0);
  const count = pulse?.count ?? 0;
  const status = pulse?.status;

  useEffect(() => {
    const isNew = count > seen.current;
    seen.current = count;
    if (!isNew || paused) return;
    const now = performance.now();
    const loud = status === "fail" || status === "warn";
    if (!loud && now - tint.current.start < STAY_MS) return;
    tint.current = { start: now, name: status === "fail" ? "--bad" : status === "warn" ? "--fact" : "" };
    target.current = { x: 0.12 + 0.76 * ((count * GOLDEN) % 1), y: 0.16 + 0.26 * ((count * GOLDEN * GOLDEN) % 1) };
  }, [count, status, paused]);

  useEffect(() => {
    const element = canvas.current;
    const pen = element?.getContext("2d");
    if (!element || !pen) return;
    const style = getComputedStyle(element);
    const colour = (name: string) => style.getPropertyValue(name).trim() || "gray";
    const lime = colour("--limelight");
    const glow = colour("--glow");
    const list = states ? (states.split(",") as FactState[]) : [];
    const beam = document.createElement("canvas");
    const beamPen = beam.getContext("2d");
    if (!beamPen) return;
    let width = 0;
    let height = 0;
    let wall: HTMLCanvasElement | undefined;
    const still = paused || !effects || matchMedia("(prefers-reduced-motion: reduce)").matches;

    function resize(scale: number): boolean {
      if (!element) return false;
      const { clientWidth, clientHeight } = element;
      if (!clientWidth || !clientHeight) return false;
      if (wall && clientWidth === width && clientHeight === height) return true;
      width = clientWidth;
      height = clientHeight;
      for (const one of [element, beam]) {
        one.width = Math.round(width * scale);
        one.height = Math.round(height * scale);
      }
      wall = paintWall(width, height, scale, lime);
      return true;
    }

    function draw(now: number) {
      const scale = Math.min(devicePixelRatio || 1, 2);
      if (!pen || !beamPen || !resize(scale) || !wall) return;
      const { open, all } = light.current;
      const x = light.current.x * width;
      const y = light.current.y * height;
      const radius = Math.max(1, Math.min(width * 0.3, height * 0.36, 190) * open);
      const strength = Math.max(0, 1 - (now - tint.current.start) / TINT_MS);
      const result = strength > 0 && tint.current.name ? colour(tint.current.name) : undefined;

      // The lit part of the wall: a soft circle, filled with the bright lines.
      beamPen.setTransform(scale, 0, 0, scale, 0, 0);
      beamPen.globalCompositeOperation = "source-over";
      beamPen.clearRect(0, 0, width, height);
      const circle = beamPen.createRadialGradient(x, y, 0, x, y, radius);
      circle.addColorStop(0, "#000");
      circle.addColorStop(0.86, "#000");
      circle.addColorStop(1, "transparent");
      beamPen.fillStyle = circle;
      beamPen.fillRect(0, 0, width, height);
      beamPen.globalCompositeOperation = "source-in";
      beamPen.drawImage(wall, 0, 0, width, height);

      pen.setTransform(scale, 0, 0, scale, 0, 0);
      pen.clearRect(0, 0, width, height);
      pen.globalAlpha = 0.6 * all;
      pen.fillStyle = glow;
      pen.fillRect(0, 0, width, height);
      pen.globalAlpha = 0.13 + 0.3 * all;
      pen.drawImage(wall, 0, 0, width, height);

      // The beam comes from a lamp above the page.
      const lamp = { x: width * 0.5 + (x - width * 0.5) * 0.35, y: -height * 0.35 };
      const away = Math.hypot(x - lamp.x, y - lamp.y);
      const angle = Math.atan2(y - lamp.y, x - lamp.x);
      const side = Math.acos(Math.min(1, radius / away));
      const cone = pen.createLinearGradient(lamp.x, lamp.y, x, y);
      cone.addColorStop(0, glow);
      cone.addColorStop(1, "transparent");
      pen.globalAlpha = 0.75 * (1 - all);
      pen.fillStyle = cone;
      pen.beginPath();
      pen.moveTo(lamp.x, lamp.y);
      pen.arc(x, y, radius, angle + Math.PI + side, angle + Math.PI - side);
      pen.fill();
      pen.beginPath();
      pen.arc(x, y, radius * 0.97, 0, 7);
      pen.globalAlpha = 0.85 * (1 - all);
      pen.fillStyle = glow;
      pen.fill();
      if (result) {
        pen.globalAlpha = 0.75 * strength;
        pen.fillStyle = result;
        pen.fill();
      }
      pen.globalAlpha = 1 - 0.6 * all;
      pen.drawImage(beam, 0, 0, width, height);

      list.forEach((fact, i) => {
        const files = Math.max(1, Math.floor(width / (FILE.width + FILE.gap)));
        const left = Math.floor(((i + 0.5) / list.length) * files) * (FILE.width + FILE.gap);
        const top = height * (0.08 + 0.52 * ((i * GOLDEN + 0.3) % 1));
        const near = Math.max(all, Math.min(1, Math.max(0, 1.25 - Math.hypot(left + FILE.width / 2 - x, top - y) / radius)));
        pen.globalAlpha = 0.62 + 0.38 * near;
        pen.fillStyle = colour(FACTS[fact]);
        pen.fillRect(left, top - near, FILE.width, 5 + 2 * near);
      });
      pen.globalAlpha = 1;
    }

    if (still) {
      light.current = { ...light.current, open: 1, all: lit ? 1 : 0 };
      const again = () => draw(performance.now());
      again();
      if (typeof ResizeObserver !== "function") return;
      const observer = new ResizeObserver(again);
      observer.observe(element);
      return () => observer.disconnect();
    }
    draw(performance.now());

    // Text lies above the light, and the mouse moves it from there as well.
    const area = element.closest<HTMLElement>("[data-stage]") ?? element.parentElement!;
    let held = false;
    const move = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      const box = element.getBoundingClientRect();
      held = true;
      target.current = { x: (event.clientX - box.left) / width, y: (event.clientY - box.top) / height };
    };
    const leave = () => {
      held = false;
    };
    area.addEventListener("pointermove", move);
    area.addEventListener("pointerleave", leave);

    let visible = true;
    const observer = typeof IntersectionObserver === "function" ? new IntersectionObserver((entries) => (visible = entries.at(-1)?.isIntersecting ?? true)) : undefined;
    observer?.observe(element);

    let last = performance.now();
    let request = requestAnimationFrame(function loop(now) {
      const wanders = sweep && !held;
      if (visible && now - last >= (wanders ? SWEEP_FRAME_MS - 2 : 0)) {
        const passed = Math.min(now - last, 100);
        last = now;
        if (wanders) target.current = { x: 0.5 + 0.36 * Math.sin(now / 5200 + 0.6), y: 0.3 + 0.1 * Math.sin(now / 3100) };
        const { x, y, open, all } = light.current;
        const ease = 1 - Math.exp(-passed / (wanders ? 900 : FOLLOW_MS));
        const wanted = lit ? 1 : 0;
        const next = {
          x: x + (target.current.x - x) * ease,
          y: y + (target.current.y - y) * ease,
          open: Math.min(1, open + (1 - open) * (1 - Math.exp(-passed / (OPEN_MS / 4))) + 0.002),
          all: Math.abs(wanted - all) < 0.004 ? wanted : all + (wanted - all) * (1 - Math.exp(-passed / OPEN_MS)),
        };
        const fades = now - tint.current.start < TINT_MS + 100;
        const moves = Math.abs(next.x - x) * width > 0.05 || Math.abs(next.y - y) * height > 0.05 || next.open !== open || next.all !== all;
        const resized = element.clientWidth !== width || element.clientHeight !== height;
        if (moves || fades || resized) {
          light.current = next;
          draw(now);
        }
      }
      request = requestAnimationFrame(loop);
    });
    return () => {
      cancelAnimationFrame(request);
      observer?.disconnect();
      area.removeEventListener("pointermove", move);
      area.removeEventListener("pointerleave", leave);
    };
  }, [states, paused, sweep, lit, effects, shown]);

  return <canvas ref={canvas} aria-hidden className="size-full" />;
}
