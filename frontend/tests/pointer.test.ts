import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { followPointer } from "../src/pointer";

let stop: () => void;
let calm = false;
const light = () => document.querySelector<HTMLElement>(".light")!;
const rings = () => [...light().children].filter((ring) => !(ring as HTMLElement).hidden) as HTMLElement[];
const move = (x = 120, y = 80) => dispatchEvent(new MouseEvent("pointermove", { clientX: x, clientY: y }));

beforeEach(() => {
  calm = false;
  document.body.innerHTML = '<header class="glass bar"></header><section class="glass"></section>';
  document.documentElement.dataset.effects = "on";
  document.documentElement.dataset.timing = "off";
  vi.stubGlobal("requestAnimationFrame", (draw: () => void) => (draw(), 0));
  vi.stubGlobal("matchMedia", () => ({ get matches() { return calm; } }));
  const place = (selector: string, left: number, top: number, right: number, bottom: number) =>
    vi.spyOn(document.querySelector(selector)!, "getBoundingClientRect").mockReturnValue({ left, top, right, bottom, width: right - left, height: bottom - top } as DOMRect);
  place(".bar", 20, 5, 820, 25);
  place("section", 20, 10, 320, 230);
  stop = followPointer();
});
afterEach(() => stop());

test("the light follows the mouse and shows the edges near it", () => {
  move();
  expect(light().hidden).toBe(false);
  expect(light().style.translate).toBe("-100px -140px");
  expect(rings()).toHaveLength(2);
  expect(rings()[1]!.style.translate).toBe("120px 150px");
  expect([rings()[1]!.style.width, rings()[1]!.style.height]).toEqual(["300px", "220px"]);
});

test("an edge below the bar does not shine through it", () => {
  move();
  expect(rings()[0]!.style.clipPath).toBe("");
  expect(rings()[1]!.style.clipPath).toBe("inset(15px 0px 0px)");
});

test.each(["speed is measured", "effects are off", "the PC asks for less motion"])("the light goes out when %s", (why) => {
  move();
  if (why.startsWith("speed")) document.documentElement.dataset.timing = "on";
  if (why.startsWith("effects")) document.documentElement.dataset.effects = "off";
  calm = why.startsWith("the PC");
  move();
  expect(light().hidden).toBe(true);
});

test("panels far from the mouse have no light", () => {
  move(1200, 80);
  expect(rings()).toHaveLength(0);
});

test("the light goes out while the page scrolls", () => {
  move();
  document.dispatchEvent(new Event("scroll"));
  expect(light().hidden).toBe(true);
  move();
  expect(light().hidden).toBe(false);
});

test("nothing stays behind", () => {
  stop();
  expect(document.querySelector(".light")).toBeNull();
});
