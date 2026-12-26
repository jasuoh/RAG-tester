import { expect, test } from "vitest";
import { fit } from "../src/components/Marquee";

// A text that is 4 em wide at its narrowest and 10 em at its widest.
const place = (room: number) => fit({ room, narrow: 4, wide: 10, largest: 100, smallest: 40 });

test("a short text gets as wide as the font allows", () => {
  expect(place(2000)).toEqual({ size: 100, stretch: 150 });
});

test("a text in between is stretched until it fills the line", () => {
  expect(place(700)).toEqual({ size: 100, stretch: 105 });
});

test("a long text is narrow first and small second", () => {
  expect(place(400)).toEqual({ size: 100, stretch: 60 });
  expect(place(200)).toEqual({ size: 50, stretch: 60 });
});

test("a text never gets too small to read, it breaks instead", () => {
  expect(place(80)).toEqual({ size: 40, stretch: 60 });
});
