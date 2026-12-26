import { useEffect, useRef, useState } from "react";
import type { Status } from "../api/client";
import { useSettings } from "../settings";
import { FactBall, type FactState, type Pulse } from "./FactBall";
import { colours, pattern } from "./webgl";

const MOST = 20;
const FRAME_MS = 33;
const WAVE_MS = 1500;
/** How far the drop turns and its surface flows per millisecond. */
const TURN = 0.00009;
const FLOW = 0.00022;
/** How quickly it follows the mouse, in milliseconds. */
const FOLLOW = 300;
/** Sharp enough on a large screen, and still little work for a small graphics chip. */
const MOST_PIXELS = 900;
const GOLDEN = 2.39996;
const STATES: FactState[] = ["open", "found", "missed"];
const COLOURS = ["--fact", "--found", "--bad", "--accent"];

type Place = [number, number, number];

/** Spreads the facts evenly around the drop. */
export function beads(count: number): Place[] {
  return Array.from({ length: count }, (_, i) => {
    const y = 1 - (2 * (i + 0.5)) / count;
    const ring = Math.sqrt(1 - y * y);
    return [Math.cos(i * GOLDEN) * ring, y, Math.sin(i * GOLDEN) * ring];
  });
}

/** Looks for the surface of a soft ball, then mirrors a made-up studio in it, with bands of
 * light and dark in the colours of the look. */
const PATTERN = `
precision highp float;
uniform float size;
uniform float time;
uniform vec2 turn;
uniform vec3 stops[5];
uniform vec3 paint[4];
/** Place of each fact and its state, or -1 without a fact. */
uniform vec4 facts[${MOST}];
/** Colour and age of the last wave. */
uniform vec4 wave;
const float RADIUS = .86;

vec3 turned(vec3 p) {
  float c = cos(turn.y), s = sin(turn.y);
  p.yz = mat2(c, s, -s, c) * p.yz;
  c = cos(turn.x); s = sin(turn.x);
  p.xz = mat2(c, s, -s, c) * p.xz;
  return p;
}
float swell(vec3 n) {
  vec3 q = n * 1.7;
  for (float i = 1.; i < 4.; i++) q += .55 / i * sin(q.yzx * (1.2 * i) + time * (.8 + .2 * i) + i * 1.7);
  float h = .013 * (sin(q.x * 1.6) + sin(q.y * 1.7 + 1.) + sin(q.z * 1.5 + 2.));
  float from = acos(clamp(n.z, -1., 1.)) / 3.1416;
  float ring = (from - wave.w * 1.1) / .07;
  return h + .03 * exp(-ring * ring) * (1. - wave.w);
}
float height(vec3 p) {
  return length(p) - RADIUS - swell(normalize(p));
}
/** Fine folds that only bend the mirror image, so the outline stays round and calm. */
vec3 folds(vec3 p) {
  vec3 q = p * 2.3;
  for (float i = 1.; i < 5.; i++) q += .62 / i * sin(q.zxy * (1.15 * i) + time * (.7 + .15 * i) + i * 2.3);
  return cos(q * 1.25);
}
float band(float at, float from, float soft, float to) {
  return smoothstep(from, from + soft, at) * (1. - smoothstep(to - soft, to, at));
}
/** What the metal mirrors, from the floor (0) to the ceiling (1): bands of light and dark. */
vec3 studio(vec3 r, float bend) {
  float at = clamp(r.y * .5 + .5 + bend, 0., 1.);
  vec3 deep = stops[0] * .4 * mix(vec3(1.), paint[3], .35);
  vec3 cool = mix(stops[2], paint[3], .28);
  vec3 white = mix(paint[3], vec3(1.), .86);
  vec3 c = mix(cool * .55, deep, smoothstep(.0, .2, at));
  c = mix(c, cool, band(at, .2, .13, .47) * .95);
  c = mix(c, white, band(at, .36, .055, .485));
  c = mix(c, deep, smoothstep(.47, .5, at));
  c = mix(c, cool * .9, smoothstep(.55, .7, at));
  c = mix(c, white, band(at, .69, .06, .86) * .95);
  c = mix(c, mix(deep, cool, .4), smoothstep(.84, .9, at) * .85);
  c = mix(c, white, band(at, .915, .02, .96) * .6);
  // A tall lamp on each side keeps the edges bright.
  float side = atan(r.x, r.z);
  c += white * exp(-pow((side - 1.75) / .16, 2.)) * .5 * (1. - r.y * r.y);
  c += mix(paint[3], white, .3) * exp(-pow((side + 1.95) / .24, 2.)) * .42 * (1. - r.y * r.y);
  return c;
}
void main() {
  vec2 p = (gl_FragCoord.xy / size - .5) * 2.;
  if (dot(p, p) > 1.) { gl_FragColor = vec4(0.); return; }
  vec3 from = vec3(p, 1.2);
  float gone = 0., near = 1., at = 0.;
  for (int i = 0; i < 26; i++) {
    at = height(from - vec3(0., 0., gone));
    near = min(near, at);
    if (at < .0015 || gone > 1.5) break;
    gone += at * .8;
  }
  float cover = 1. - smoothstep(.002, .002 + 3. / size, near);
  if (cover <= 0.) { gl_FragColor = vec4(0.); return; }
  vec3 hit = from - vec3(0., 0., gone);
  vec2 e = vec2(.004, 0.);
  vec3 n = normalize(vec3(height(hit + e.xyy) - height(hit - e.xyy), height(hit + e.yxy) - height(hit - e.yxy), height(hit + e.yyx) - height(hit - e.yyx)));
  vec3 out_ = normalize(hit);
  vec3 fold = folds(out_);
  n = normalize(n + (fold - out_ * dot(fold, out_)) * .13);
  // Each fact is a bead of glass that sits in the metal and lights what is around it.
  vec3 light = vec3(0.), glass = vec3(0.);
  float inside = 0.;
  for (int i = 0; i < ${MOST}; i++) {
    vec4 fact = facts[i];
    if (fact.w < 0.) continue;
    vec3 where = turned(fact.xyz);
    float away = length(out_ - where);
    vec3 ink = fact.w < .5 ? paint[0] : fact.w < 1.5 ? paint[1] : paint[2];
    light += ink * exp(-away * away * 70.) * .6;
    float bead = 1. - smoothstep(.058, .058 + 3. / size, away);
    if (bead > 0.) {
      vec3 bump = normalize(out_ + (out_ - where) * 15.);
      float shine = pow(max(dot(bump, normalize(vec3(-.4, .6, .7))), 0.), 40.);
      float lit = max(dot(bump, normalize(vec3(.35, -.6, .55))), 0.);
      glass = ink * (.85 + .45 * lit) + (ink * .5 + .3) * lit * lit + shine * .9;
      inside = bead;
    }
    float groove = (away - .074) / .012;
    n = normalize(n + (where - out_) * 3.2 * exp(-groove * groove));
  }
  vec3 r = reflect(vec3(0., 0., -1.), n);
  vec3 c = studio(r, fold.x * .075 + fold.y * .05);
  float rim = pow(1. - max(n.z, 0.), 3.);
  c = mix(c, mix(stops[2], vec3(1.), .5), rim * .45) + light * (.35 + .65 * max(n.z, 0.));
  float ring = (acos(clamp(out_.z, -1., 1.)) / 3.1416 - wave.w * 1.1) / .06;
  c += wave.rgb * exp(-ring * ring) * (1. - wave.w) * .8;
  c = mix(c, glass, inside);
  c = c / max(1., max(c.r, max(c.g, c.b)));
  gl_FragColor = vec4(c, 1.) * cover;
}`;

interface Props {
  facts: FactState[];
  paused?: boolean;
  pulse?: Pulse;
}

/** A drop of liquid metal: the corpus, with the planted facts as beads of light in it.
 * The mouse turns it, and every finished check sends a wave over it, in red or amber if
 * there is something to look at. It stands still while speed is measured. */
export function MetalDrop(props: Props) {
  const [flat, setFlat] = useState(false);
  return flat ? <FactBall {...props} /> : <Drop {...props} onMissing={() => setFlat(true)} />;
}

/** `onMissing` is told when this browser cannot draw it. */
function Drop({ facts, paused = false, pulse, onMissing }: Props & { onMissing: () => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const moment = useRef({ turn: 1.15, flow: 5.2, x: 0, y: 0 });
  const wave = useRef<{ start: number; status?: Status }>(undefined);
  const { effects, shown } = useSettings();
  const states = facts.join();
  const count = pulse?.count ?? 0;
  const status = pulse?.status;
  const seen = useRef(count);
  const missing = useRef(onMissing);

  useEffect(() => {
    if (count > seen.current && !paused) wave.current = { start: performance.now(), status };
    seen.current = count;
  }, [count, status, paused]);

  useEffect(() => {
    const element = canvas.current;
    const made = element && pattern(element, PATTERN, { alpha: true, premultipliedAlpha: true });
    if (!element) return;
    if (!made) return missing.current();
    const { gl, program, fast } = made;
    const place = (name: string) => gl.getUniformLocation(program, name);
    const list = states ? (states.split(",") as FactState[]).slice(0, MOST) : [];
    const paint = colours(COLOURS);
    const spots = beads(list.length);
    gl.uniform3fv(place("stops"), colours([1, 2, 3, 4, 5].map((stop) => `--metal-${stop}`)));
    gl.uniform3fv(place("paint"), paint);
    gl.uniform4fv(
      place("facts"),
      Array.from({ length: MOST }, (_, i) => (spots[i] ? [...spots[i], STATES.indexOf(list[i]!)] : [0, 0, 0, -1])).flat(),
    );
    const [size, time, turn, ring] = [place("size"), place("time"), place("turn"), place("wave")];

    function draw(now = performance.now()) {
      if (!element) return;
      const side = Math.min(MOST_PIXELS, Math.round(element.clientWidth * Math.min(devicePixelRatio || 1, 2))) || 1;
      if (element.width !== side) {
        element.width = side;
        element.height = side;
      }
      gl.viewport(0, 0, side, side);
      gl.uniform1f(size, side);
      gl.uniform1f(time, moment.current.flow);
      gl.uniform2f(turn, moment.current.turn + moment.current.x, moment.current.y);
      const age = wave.current ? Math.min(1, Math.max(0, now - wave.current.start) / WAVE_MS) : 1;
      const loud = wave.current?.status === "fail" ? 2 : wave.current?.status === "warn" ? 0 : 3;
      gl.uniform4f(ring, paint[loud * 3]!, paint[loud * 3 + 1]!, paint[loud * 3 + 2]!, age);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }

    draw();
    if (paused || !effects || !fast || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let target = { x: 0, y: 0 };
    const move = (event: PointerEvent) => {
      const box = element.getBoundingClientRect();
      target = { x: ((event.clientX - box.left) / box.width - 0.5) * 1.6, y: ((event.clientY - box.top) / box.height - 0.5) * 1.1 };
    };
    const leave = () => {
      target = { x: 0, y: 0 };
    };
    element.addEventListener("pointermove", move);
    element.addEventListener("pointerleave", leave);
    let visible = true;
    const observer = typeof IntersectionObserver === "function" ? new IntersectionObserver((entries) => (visible = entries.at(-1)?.isIntersecting ?? true)) : undefined;
    observer?.observe(element);

    let last = 0;
    let request = requestAnimationFrame(function loop(now) {
      if (visible && now - last >= FRAME_MS - 2) {
        const passed = last ? Math.min(now - last, 100) : 0;
        last = now;
        const part = 1 - Math.exp(-passed / FOLLOW);
        const { turn, flow, x, y } = moment.current;
        moment.current = { turn: turn + passed * TURN, flow: flow + passed * FLOW, x: x + (target.x - x) * part, y: y + (target.y - y) * part };
        draw(now);
      }
      request = requestAnimationFrame(loop);
    });
    return () => {
      cancelAnimationFrame(request);
      observer?.disconnect();
      element.removeEventListener("pointermove", move);
      element.removeEventListener("pointerleave", leave);
    };
  }, [states, paused, effects, shown]);

  return (
    <div className="grid size-full place-items-center [container-type:size]">
      <canvas ref={canvas} aria-hidden className="size-[min(100cqw,100cqh)]" />
    </div>
  );
}
