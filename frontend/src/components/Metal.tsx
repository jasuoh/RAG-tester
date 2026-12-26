import { useEffect, useRef } from "react";
import { useSettings } from "../settings";
import { colours, pattern } from "./webgl";

/** Drawn small and stretched: the pattern is soft, and the PC has better things to do. */
const WIDTH = 480;
const HEIGHT = 270;
const FRAME_MS = 33;
/** How far the pattern flows per millisecond. */
const FLOW = 0.00011;
/** How quickly the bend follows the mouse, in milliseconds. */
const FOLLOW = 350;
/** Scrolling needs every frame for itself, so the metal rests until it is over. */
const SCROLL_REST_MS = 200;
const START = 0.8;
/** Folds a surface, then colours it like metal: the steeper it is, the further along the stops. */
const PATTERN = `
precision highp float;
uniform vec2 size;
uniform float time;
/** Where the mouse is, from 0 to 1, and how strongly it bends the metal. */
uniform vec3 mouse;
uniform vec3 stops[5];
float surface(vec2 p) {
  for (float i = 1.; i < 5.; i++) {
    p.x += .7 / i * sin(i * 1.35 * p.y + time + i * 1.3);
    p.y += .6 / i * cos(i * 1.25 * p.x - time * .7 + i * 2.1);
  }
  return sin(p.x * 1.1) * cos(p.y * 1.1) + .35 * sin(p.x * 1.7 + p.y);
}
void main() {
  vec2 p = (gl_FragCoord.xy - .5 * size) / size.y * 1.9 + vec2(2.3, .9);
  vec2 away = (gl_FragCoord.xy - mouse.xy * size) / size.y;
  p -= away * mouse.z * 1.1 * exp(-9. * dot(away, away));
  float step = .01;
  float height = surface(p);
  vec3 slope = normalize(vec3(height - surface(p + vec2(step, 0.)), height - surface(p + vec2(0., step)), step * 1.4));
  float at = 4. * clamp(.44 + .34 * slope.y + .22 * slope.x + .12 * sin(height * 3.), 0., 1.);
  vec3 colour = mix(stops[0], stops[1], smoothstep(0., 1., at));
  colour = mix(colour, stops[2], smoothstep(1., 2., at));
  colour = mix(colour, stops[3], smoothstep(2., 2.7, at));
  colour = mix(colour, stops[4], smoothstep(3., 4., at));
  // Quiet, because the drop in front of it is the thing to look at.
  colour = mix(stops[0], colour, .55);
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  gl_FragColor = vec4(colour + grain / 128., 1.);
}`;

type Mouse = { x: number; y: number; bend: number };

type Painter = { draw: (time: number, mouse: Mouse) => void; fast: boolean };

/** Draws the metal at a moment. It is fast only with a graphics card, and missing without WebGL. */
function painter(canvas: HTMLCanvasElement): Painter | undefined {
  const made = pattern(canvas, PATTERN, { alpha: false });
  if (!made) return;
  const { gl, program, fast } = made;
  gl.uniform2f(gl.getUniformLocation(program, "size"), WIDTH, HEIGHT);
  gl.uniform3fv(gl.getUniformLocation(program, "stops"), colours([1, 2, 3, 4, 5].map((stop) => `--metal-${stop}`)));
  const time = gl.getUniformLocation(program, "time");
  const at = gl.getUniformLocation(program, "mouse");
  const draw = (now: number, mouse: Mouse) => {
    gl.uniform1f(time, now);
    gl.uniform3f(at, mouse.x, mouse.y, mouse.bend);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  return { draw, fast };
}

/** Liquid metal behind the page. It stands still while a rehearsal measures this PC. */
export function Metal({ still }: { still: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const moment = useRef(START);
  const mouse = useRef<Mouse>({ x: 0.5, y: 0.5, bend: 0 });
  const { effects, shown } = useSettings();

  useEffect(() => {
    const metal = canvas.current && painter(canvas.current);
    if (!metal) return;
    const { draw, fast } = metal;
    draw(moment.current, mouse.current);
    if (still || !fast || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let target = mouse.current;
    const move = (event: PointerEvent) => {
      target = { x: event.clientX / innerWidth, y: 1 - event.clientY / innerHeight, bend: 1 };
    };
    const leave = () => {
      target = { ...target, bend: 0 };
    };
    let scrolled = -SCROLL_REST_MS;
    const scroll = () => {
      scrolled = performance.now();
    };
    // Lists inside a panel scroll too, and their events do not bubble.
    document.addEventListener("scroll", scroll, { passive: true, capture: true });
    window.addEventListener("pointermove", move, { passive: true });
    document.documentElement.addEventListener("pointerleave", leave);
    let last = 0;
    let request = requestAnimationFrame(function loop(now) {
      if (now - last >= FRAME_MS && now - scrolled >= SCROLL_REST_MS) {
        const passed = Math.min(now - last, 100);
        last = now;
        moment.current += passed * FLOW;
        const part = 1 - Math.exp(-passed / FOLLOW);
        const { x, y, bend } = mouse.current;
        mouse.current = { x: x + (target.x - x) * part, y: y + (target.y - y) * part, bend: bend + (target.bend - bend) * part };
        draw(moment.current, mouse.current);
      }
      request = requestAnimationFrame(loop);
    });
    return () => {
      cancelAnimationFrame(request);
      document.removeEventListener("scroll", scroll, { capture: true });
      window.removeEventListener("pointermove", move);
      document.documentElement.removeEventListener("pointerleave", leave);
    };
  }, [still, effects, shown]);

  // Without preserveDrawingBuffer a new look needs a new canvas.
  return effects ? <canvas key={shown} ref={canvas} width={WIDTH} height={HEIGHT} aria-hidden className="fixed inset-0 -z-10 size-full" /> : null;
}
