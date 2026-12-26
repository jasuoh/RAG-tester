import { fireEvent, render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { Spotlight } from "../src/components/Spotlight";
import { applySettings, saveSettings } from "../src/settings";

const frame = vi.fn(() => 1);
const pool = vi.fn(() => ({ addColorStop() {} }));
const clear = vi.fn();

function reduceMotion(matches: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches, addEventListener() {}, removeEventListener() {} }));
}

beforeEach(() => {
  frame.mockClear();
  vi.stubGlobal("requestAnimationFrame", frame);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const known: Record<string, unknown> = { createRadialGradient: pool, createLinearGradient: () => pool.getMockImplementation()!(), clearRect: clear };
  const context = new Proxy({}, { get: (_, name) => known[name as string] ?? (() => {}), set: () => true });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
  vi.spyOn(HTMLCanvasElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(HTMLCanvasElement.prototype, "clientHeight", "get").mockReturnValue(400);
  vi.spyOn(performance, "now").mockReturnValue(0);
  reduceMotion(false);
  applySettings();
});

/** Runs frames up to a moment and says whether the last one was drawn, and where the light was. */
function at(now: number) {
  const next = (time: number) => (frame.mock.lastCall as unknown as [(now: number) => void])[0](time);
  for (let time = now - 1500; time < now; time += 50) next(time);
  clear.mockClear();
  pool.mockClear();
  next(now);
  return { drawn: clear.mock.calls.length > 0, x: (pool.mock.calls[0] as unknown as number[] | undefined)?.[0] };
}

test("searches the wall when nothing is being timed", () => {
  render(<Spotlight facts={["open"]} sweep />);
  expect(at(4000).x).not.toBe(at(8000).x);
});

test("stands still while speed is measured", () => {
  render(<Spotlight facts={["open"]} sweep paused />);
  expect(clear).toHaveBeenCalled();
  expect(frame).not.toHaveBeenCalled();
});

test("stands still when the system asks for less motion", () => {
  reduceMotion(true);
  render(<Spotlight facts={["open"]} sweep />);
  expect(frame).not.toHaveBeenCalled();
});

test("stands still when effects are off", () => {
  saveSettings({ effects: false });
  render(<Spotlight facts={["open"]} sweep />);
  expect(frame).not.toHaveBeenCalled();
});

test("draws nothing while nothing changes", () => {
  render(<Spotlight facts={["found"]} />);
  expect(at(9000).drawn).toBe(false);
});

const run = (from: number, to: number) => {
  for (let time = from; time < to; time += 50) (frame.mock.lastCall as unknown as [(now: number) => void])[0](time);
  return (pool.mock.lastCall as unknown as number[])[0]!;
};

test("a finished check moves the light on", () => {
  const { rerender } = render(<Spotlight facts={["open"]} pulse={{ count: 1, status: "pass" }} />);
  const before = run(50, 5000);
  rerender(<Spotlight facts={["open"]} pulse={{ count: 2, status: "pass" }} />);
  expect(Math.abs(run(5000, 9000) - before)).toBeGreaterThan(50);
});

test("follows the mouse", () => {
  const { container } = render(<Spotlight facts={[]} />);
  run(50, 5000);
  fireEvent(container.querySelector("canvas")!.parentElement!, new MouseEvent("pointermove", { clientX: 100, clientY: 100, bubbles: true }));
  expect(run(5000, 9000)).toBeCloseTo(100, -1);
});

test("is not drawn while it is scrolled out of view", () => {
  let see: (entries: { isIntersecting: boolean }[]) => void = () => {};
  vi.stubGlobal("IntersectionObserver", function (callback: typeof see) {
    see = callback;
    return { observe() {}, disconnect() {} };
  });
  render(<Spotlight facts={["open"]} sweep />);
  see([{ isIntersecting: false }]);
  expect(at(5000).drawn).toBe(false);
  see([{ isIntersecting: true }]);
  expect(at(7000).drawn).toBe(true);
});

test("a browser without canvas shows the page without it", () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  render(<Spotlight facts={["open"]} sweep />);
  expect(frame).not.toHaveBeenCalled();
});
