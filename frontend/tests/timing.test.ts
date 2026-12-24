import { expect, test } from "vitest";
import { restsNow, setTiming } from "../src/timing";

test("the background rests only while speed is measured, if we can see that", () => {
  setTiming(true);
  expect(restsNow(true)).toBe(true);
  setTiming(false);
  expect(restsNow(true)).toBe(false);
});

test("away from the live page it rests during the whole rehearsal", () => {
  setTiming(undefined);
  expect(restsNow(true)).toBe(true);
  expect(restsNow(false)).toBe(false);
});

test("the light near the mouse rests as well", () => {
  setTiming(true);
  expect(document.documentElement.dataset.timing).toBe("on");
  setTiming(undefined);
  expect(document.documentElement.dataset.timing).toBe("off");
});
