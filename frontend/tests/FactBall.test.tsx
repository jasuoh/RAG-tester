import { render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { FactBall } from "../src/components/FactBall";

const frame = vi.fn(() => 1);
const arc = vi.fn();

function reduceMotion(matches: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches, addEventListener() {}, removeEventListener() {} }));
}

beforeEach(() => {
  frame.mockClear();
  vi.stubGlobal("requestAnimationFrame", frame);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const context = new Proxy({}, { get: (_, name) => (name === "arc" ? arc : () => {}), set: () => true });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
  reduceMotion(false);
});

test("turns when nothing is being timed", () => {
  render(<FactBall facts={["open"]} />);
  expect(frame).toHaveBeenCalled();
});

test("stands still while speed is measured", () => {
  render(<FactBall facts={["open"]} paused />);
  expect(frame).not.toHaveBeenCalled();
});

test("stands still when the system asks for less motion", () => {
  reduceMotion(true);
  render(<FactBall facts={["open"]} />);
  expect(frame).not.toHaveBeenCalled();
});

function sizeAt(now: number): number {
  arc.mockClear();
  (frame.mock.lastCall as unknown as [(now: number) => void])[0](now);
  return arc.mock.calls.reduce((sum, [, , radius]) => sum + radius, 0);
}

test("a finished check sends a wave through the dots", () => {
  vi.spyOn(performance, "now").mockReturnValue(1000);
  const { rerender } = render(<FactBall facts={["open"]} pulse={{ count: 1, status: "pass" }} />);
  const calm = sizeAt(1200);
  rerender(<FactBall facts={["open"]} pulse={{ count: 2, status: "pass" }} />);
  expect(sizeAt(1500)).toBeGreaterThan(calm * 1.05);
  expect(sizeAt(9000)).toBeLessThan(calm * 1.02);
});

test("is not drawn while it is scrolled out of view", () => {
  let see: (entries: { isIntersecting: boolean }[]) => void = () => {};
  vi.stubGlobal("IntersectionObserver", function (callback: typeof see) {
    see = callback;
    return { observe() {}, disconnect() {} };
  });
  render(<FactBall facts={["open"]} />);
  see([{ isIntersecting: false }]);
  expect(sizeAt(5000)).toBe(0);
  see([{ isIntersecting: true }]);
  expect(sizeAt(6000)).toBeGreaterThan(0);
});
