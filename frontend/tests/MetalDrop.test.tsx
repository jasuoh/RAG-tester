import { render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { beads, MetalDrop } from "../src/components/MetalDrop";
import { applySettings, saveSettings } from "../src/settings";

const frame = vi.fn(() => 1);
const draw = vi.fn();
const wave = vi.fn();
let renderer = "";
let kinds: string[] = [];

function reduceMotion(matches: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches, addEventListener() {}, removeEventListener() {} }));
}

beforeEach(() => {
  frame.mockClear();
  draw.mockClear();
  wave.mockClear();
  kinds = [];
  renderer = "Mesa Intel(R) UHD Graphics 630";
  vi.stubGlobal("requestAnimationFrame", frame);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const context = new Proxy({}, { get: (_, name) => (name === "drawArrays" ? draw : name === "uniform4f" ? wave : name === "getParameter" ? () => renderer : () => 1) });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(((kind: string) => {
    kinds.push(kind);
    return context;
  }) as never);
  localStorage.clear();
  reduceMotion(false);
  applySettings();
});

const next = (now: number) => (frame.mock.lastCall as unknown as [(now: number) => void])[0](now);

test("turns when nothing is being timed", () => {
  render(<MetalDrop facts={["open"]} />);
  expect(draw).toHaveBeenCalled();
  expect(frame).toHaveBeenCalled();
});

test("is drawn once and stands still while speed is measured", () => {
  render(<MetalDrop facts={["open"]} paused />);
  expect(draw).toHaveBeenCalledTimes(1);
  expect(frame).not.toHaveBeenCalled();
});

test("stands still when the system asks for less motion", () => {
  reduceMotion(true);
  render(<MetalDrop facts={["open"]} />);
  expect(frame).not.toHaveBeenCalled();
});

test("stands still when effects are off", () => {
  saveSettings({ effects: false });
  render(<MetalDrop facts={["open"]} />);
  expect(draw).toHaveBeenCalledTimes(1);
  expect(frame).not.toHaveBeenCalled();
});

test.each(["Google SwiftShader", "llvmpipe (LLVM 15.0.7, 256 bits)"])("stands still when the processor draws it: %s", (name) => {
  renderer = name;
  render(<MetalDrop facts={["open"]} />);
  expect(draw).toHaveBeenCalledTimes(1);
  expect(frame).not.toHaveBeenCalled();
});

test("a browser without WebGL shows the ball of dots", () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(((kind: string) => {
    kinds.push(kind);
    return null;
  }) as never);
  render(<MetalDrop facts={["open"]} />);
  expect(kinds).toContain("2d");
  expect(draw).not.toHaveBeenCalled();
});

test("a finished check sends a wave over the metal, which fades", () => {
  vi.spyOn(performance, "now").mockReturnValue(1000);
  const { rerender } = render(<MetalDrop facts={["open"]} pulse={{ count: 1, status: "pass" }} />);
  rerender(<MetalDrop facts={["open"]} pulse={{ count: 2, status: "pass" }} />);
  next(1400);
  const age = wave.mock.lastCall![4];
  expect(age).toBeGreaterThan(0);
  expect(age).toBeLessThan(1);
  next(9000);
  expect(wave.mock.lastCall![4]).toBe(1);
});

test("facts sit all around the drop, and one half of them faces the viewer", () => {
  const places = beads(20);
  expect(places).toHaveLength(20);
  for (const [x, y, z] of places) expect(Math.hypot(x, y, z)).toBeCloseTo(1);
  const front = places.filter(([, , z]) => z > 0).length;
  expect(front).toBeGreaterThanOrEqual(8);
  expect(front).toBeLessThanOrEqual(12);
});
