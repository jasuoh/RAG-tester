import { useEffect, useRef } from "react";
import { useSettings } from "../settings";

/** Drawn small and stretched: the pattern is soft, and the PC has better things to do. */
const WIDTH = 480;
const HEIGHT = 270;
const FRAME_MS = 80;
const START = 0.8;

const CORNERS = "attribute vec2 corner; void main() { gl_Position = vec4(corner, 0., 1.); }";
/** Folds a surface, then colours it like metal: the steeper it is, the further along the stops. */
const PATTERN = `
precision highp float;
uniform vec2 size;
uniform float time;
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
  float step = .01;
  float height = surface(p);
  vec3 slope = normalize(vec3(height - surface(p + vec2(step, 0.)), height - surface(p + vec2(0., step)), step * 1.4));
  float at = 4. * clamp(.44 + .34 * slope.y + .22 * slope.x + .12 * sin(height * 3.), 0., 1.);
  vec3 colour = mix(stops[0], stops[1], smoothstep(0., 1., at));
  colour = mix(colour, stops[2], smoothstep(1., 2., at));
  colour = mix(colour, stops[3], smoothstep(2., 2.7, at));
  gl_FragColor = vec4(mix(colour, stops[4], smoothstep(3., 4., at)), 1.);
}`;

/** The build shortens #ffffff to #fff, so both are read. */
export function rgb(text: string): number[] {
  const hex = text.trim().slice(1);
  const full = hex.length === 3 ? hex.replace(/./g, "$&$&") : hex;
  return [0, 2, 4].map((i) => (parseInt(full.slice(i, i + 2), 16) || 0) / 255);
}

function stops(): number[] {
  const style = getComputedStyle(document.documentElement);
  return [1, 2, 3, 4, 5].flatMap((stop) => rgb(style.getPropertyValue(`--metal-${stop}`)));
}

/** Returns a function that draws the metal at a moment, or nothing without WebGL. */
function painter(canvas: HTMLCanvasElement): ((time: number) => void) | undefined {
  const gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });
  const program = gl?.createProgram();
  if (!gl || !program) return;
  for (const [type, source] of [
    [gl.VERTEX_SHADER, CORNERS],
    [gl.FRAGMENT_SHADER, PATTERN],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) return;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const corner = gl.getAttribLocation(program, "corner");
  gl.enableVertexAttribArray(corner);
  gl.vertexAttribPointer(corner, 2, gl.FLOAT, false, 0, 0);
  gl.uniform2f(gl.getUniformLocation(program, "size"), WIDTH, HEIGHT);
  gl.uniform3fv(gl.getUniformLocation(program, "stops"), stops());
  const time = gl.getUniformLocation(program, "time");
  return (now) => {
    gl.uniform1f(time, now);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

/** Liquid metal behind the page. It stands still while a rehearsal measures this PC. */
export function Metal({ still }: { still: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const moment = useRef(START);
  const { effects, shown } = useSettings();

  useEffect(() => {
    const draw = canvas.current && painter(canvas.current);
    if (!draw) return;
    draw(moment.current);
    if (still || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let last = 0;
    let request = requestAnimationFrame(function loop(now) {
      if (now - last >= FRAME_MS) {
        moment.current += last ? Math.min(now - last, 200) * 0.00004 : 0;
        last = now;
        draw(moment.current);
      }
      request = requestAnimationFrame(loop);
    });
    return () => cancelAnimationFrame(request);
  }, [still, effects, shown]);

  // Without preserveDrawingBuffer a new look needs a new canvas.
  return effects ? <canvas key={shown} ref={canvas} width={WIDTH} height={HEIGHT} aria-hidden className="fixed inset-0 -z-10 size-full" /> : null;
}
