import { fireEvent, render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { Metal } from "../src/components/Metal";
import { rgb } from "../src/components/webgl";
import { applySettings, saveSettings } from "../src/settings";

const frame = vi.fn(() => 1);
const draw = vi.fn();
const mouse = vi.fn();
let renderer = "";

function reduceMotion(matches: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches, addEventListener() {}, removeEventListener() {} }));
}

beforeEach(() => {
  frame.mockClear();
  draw.mockClear();
  mouse.mockClear();
  renderer = "Mesa Intel(R) UHD Graphics 630";
  vi.stubGlobal("requestAnimationFrame", frame);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const context = new Proxy({}, { get: (_, name) => (name === "drawArrays" ? draw : name === "uniform3f" ? mouse : name === "getParameter" ? () => renderer : () => 1) });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
  reduceMotion(false);
  applySettings();
});

test("flows while no rehearsal runs", () => {
  render(<Metal still={false} />);
  expect(draw).toHaveBeenCalled();
  expect(frame).toHaveBeenCalled();
});

test("is drawn once and stands still during a rehearsal", () => {
  render(<Metal still />);
  expect(draw).toHaveBeenCalledTimes(1);
  expect(frame).not.toHaveBeenCalled();
});

test("bends softly towards the mouse", () => {
  render(<Metal still={false} />);
  fireEvent.pointerMove(window, { clientX: innerWidth, clientY: 0 });
  const next = () => (frame.mock.lastCall as unknown as [(now: number) => void])[0];
  next()(1000);
  const [, , , first] = mouse.mock.lastCall!;
  next()(1100);
  const [, , , second] = mouse.mock.lastCall!;
  expect(first).toBeGreaterThan(0);
  expect(second).toBeGreaterThan(first);
  expect(second).toBeLessThan(1);
});

test("stands still when the system asks for less motion", () => {
  reduceMotion(true);
  render(<Metal still={false} />);
  expect(frame).not.toHaveBeenCalled();
});

test.each(["Google SwiftShader", "llvmpipe (LLVM 15.0.7, 256 bits)"])("stands still when the processor draws it: %s", (name) => {
  renderer = name;
  render(<Metal still={false} />);
  expect(draw).toHaveBeenCalledTimes(1);
  expect(frame).not.toHaveBeenCalled();
});

test("is gone when effects are off", () => {
  saveSettings({ effects: false });
  const { container } = render(<Metal still={false} />);
  expect(container.querySelector("canvas")).toBeNull();
});

test("a browser without WebGL shows the page without it", () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  render(<Metal still={false} />);
  expect(frame).not.toHaveBeenCalled();
});

test.each([
  ["#ffffff", [1, 1, 1]],
  ["#fff", [1, 1, 1]],
  [" #ff0033 ", [1, 0, 0.2]],
])("reads the colour %s, also as the build shortens it", (text, wanted) => {
  expect(rgb(text)).toEqual(wanted);
});

test("rests while the page scrolls, then flows on", () => {
  render(<Metal still={false} />);
  const at = (now: number) => {
    vi.spyOn(performance, "now").mockReturnValue(now);
    draw.mockClear();
    (frame.mock.lastCall as unknown as [(now: number) => void])[0](now);
    return draw.mock.calls.length;
  };
  expect(at(1000)).toBe(1);
  fireEvent.scroll(document);
  expect(at(1100)).toBe(0);
  expect(at(1400)).toBe(1);
});
