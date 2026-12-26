import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { THEMES } from "../src/settings";

type Colour = [number, number, number, number];
const css = readFileSync("src/styles/theme.css", "utf8");

const blocks = [...css.matchAll(/^((?:(?:\[data-theme="\w+"\]|\.stage| )+[,\s]*)+){([^}]*)}/gm)];

/** What applies to an element with these selectors, the strongest last. */
function tokens(selectors: string[]): Record<string, string> {
  const own = selectors.flatMap((selector) => blocks.filter((m) => m[1]!.split(",").some((one) => one.trim() === selector)));
  return Object.fromEntries(own.flatMap((block) => [...block[2]!.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2]])));
}

function colour(text: string | undefined): Colour {
  const hex = /^#([0-9a-f]{6})$/i.exec(text ?? "")?.[1];
  if (hex) return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)).concat(1) as Colour;
  const parts = /^rgb\((\d+) (\d+) (\d+) \/ ([\d.]+)\)$/.exec(text ?? "")?.slice(1).map(Number);
  if (!parts) throw new Error(`cannot read colour ${text}`);
  return parts as Colour;
}

function over(top: Colour, below: Colour): Colour {
  const mix = (i: 0 | 1 | 2) => top[i] * top[3] + below[i] * (1 - top[3]);
  return [mix(0), mix(1), mix(2), 1];
}

function light([r, g, b]: Colour): number {
  const part = (v: number) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
  return 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b);
}

function contrast(a: Colour, b: Colour): number {
  const [low, high] = [light(a), light(b)].sort((x, y) => x - y) as [number, number];
  return (high + 0.05) / (low + 0.05);
}

const inks = ["ink", "mute", "found-ink", "fact-ink", "bad-ink"];

const places = THEMES.flatMap((theme) => {
  const page = [`[data-theme="${theme}"]`];
  return [
    [`the ${theme} page`, page],
    [`the ${theme} stage`, [...page, ".stage", `[data-theme="${theme}"] .stage`]],
  ] as const;
});

test.each(places)("text is readable on %s", (_, selectors) => {
  const t = tokens([...selectors]);
  const weak: string[] = [];
  for (const below of ["base", "panel", ...(t.deep ? ["deep"] : [])]) {
    const page = colour(t[below]);
    for (const [name, surface] of [
      ["plain", page],
      ["selected", over(colour(t.selected), page)],
      ["code", colour(t.code)],
    ] as const) {
      for (const ink of inks) {
        const value = contrast(colour(t[ink]), surface);
        if (value < 4.5) weak.push(`${ink} on ${name} ${below}: ${value.toFixed(2)}`);
      }
    }
    // Signs without words: a bar, a filled icon.
    for (const sign of ["fill", "accent", "found", "fact", "bad"]) {
      const value = contrast(colour(t[sign]), page);
      if (value < 3) weak.push(`${sign} on ${below}: ${value.toFixed(2)}`);
    }
  }
  for (const sign of ["fact", "bad"]) if (contrast(colour(t.mark), colour(t[sign])) < 3) weak.push(`mark on ${sign}`);
  if (contrast(colour(t["button-ink"]), colour(t.button)) < 4.5) weak.push("button");
  expect(weak).toEqual([]);
});
