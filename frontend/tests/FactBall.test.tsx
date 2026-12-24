import { render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { FactBall } from "../src/components/FactBall";

const frame = vi.fn(() => 1);

function reduceMotion(matches: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches, addEventListener() {}, removeEventListener() {} }));
}

beforeEach(() => {
  frame.mockClear();
  vi.stubGlobal("requestAnimationFrame", frame);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  const context = new Proxy({}, { get: () => () => {}, set: () => true });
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
