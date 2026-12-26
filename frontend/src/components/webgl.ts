/** Names of drivers that draw with the processor, which a rehearsal needs for itself. */
const SOFTWARE = /swiftshader|llvmpipe|softpipe|software|basic render/i;

const CORNERS = "attribute vec2 corner; void main() { gl_Position = vec4(corner, 0., 1.); }";

export interface Pattern {
  gl: WebGLRenderingContext;
  program: WebGLProgram;
  /** Whether a graphics card draws it. */
  fast: boolean;
}

/** Prepares one pattern that fills the canvas. Missing without WebGL. */
export function pattern(canvas: HTMLCanvasElement, source: string, options: WebGLContextAttributes): Pattern | undefined {
  const gl = canvas.getContext("webgl", { antialias: false, powerPreference: "low-power", ...options });
  const program = gl?.createProgram();
  if (!gl || !program) return;
  for (const [type, text] of [
    [gl.VERTEX_SHADER, CORNERS],
    [gl.FRAGMENT_SHADER, source],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) return;
    gl.shaderSource(shader, text);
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
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const renderer = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  return { gl, program, fast: !SOFTWARE.test(renderer) };
}

/** The build shortens #ffffff to #fff, so both are read. */
export function rgb(text: string): number[] {
  const hex = text.trim().slice(1);
  const full = hex.length === 3 ? hex.replace(/./g, "$&$&") : hex;
  return [0, 2, 4].map((i) => (parseInt(full.slice(i, i + 2), 16) || 0) / 255);
}

export const colours = (names: string[]): number[] => {
  const style = getComputedStyle(document.documentElement);
  return names.flatMap((name) => rgb(style.getPropertyValue(name)));
};
