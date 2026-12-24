import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { followPointer } from "../src/pointer";

let stop: () => void;
let calm = false;
const panel = () => document.querySelector<HTMLElement>(".glass")!;
const move = () => dispatchEvent(new MouseEvent("pointermove", { clientX: 120, clientY: 80 }));

beforeEach(() => {
  calm = false;
  document.body.innerHTML = '<div class="glass"></div>';
  document.documentElement.dataset.effects = "on";
  document.documentElement.dataset.timing = "off";
  vi.stubGlobal("requestAnimationFrame", (draw: () => void) => (draw(), 0));
  vi.stubGlobal("matchMedia", () => ({ get matches() { return calm; } }));
  vi.spyOn(panel(), "getBoundingClientRect").mockReturnValue({ left: 20, top: 30, right: 320, bottom: 230 } as DOMRect);
  stop = followPointer();
});
afterEach(() => stop());

test("the light follows the mouse", () => {
  move();
  expect([panel().style.getPropertyValue("--x"), panel().style.getPropertyValue("--y")]).toEqual(["100px", "50px"]);
});

test.each(["speed is measured", "effects are off", "the PC asks for less motion"])("the light goes out when %s", (why) => {
  move();
  if (why.startsWith("speed")) document.documentElement.dataset.timing = "on";
  if (why.startsWith("effects")) document.documentElement.dataset.effects = "off";
  calm = why.startsWith("the PC");
  move();
  expect(panel().style.getPropertyValue("--x")).toBe("");
});

test("panels far from the mouse stay as they are", () => {
  dispatchEvent(new MouseEvent("pointermove", { clientX: 900, clientY: 80 }));
  expect(panel().style.getPropertyValue("--x")).toBe("");
});
