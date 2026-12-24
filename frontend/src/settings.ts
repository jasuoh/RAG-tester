import { useSyncExternalStore } from "react";

export type Theme = "auto" | "dark" | "light";
interface Stored {
  theme: Theme;
  effects: boolean;
}

const KEY = "rag-tester";
const listeners = new Set<() => void>();

function read(): Stored {
  try {
    const { theme, effects } = JSON.parse(localStorage.getItem(KEY) ?? "{}") as Partial<Stored>;
    return { theme: theme === "dark" || theme === "light" ? theme : "auto", effects: effects !== false };
  } catch {
    return { theme: "auto", effects: true };
  }
}

/** Puts the saved look on the page. */
export function applySettings(): void {
  const { theme, effects } = read();
  const light = matchMedia("(prefers-color-scheme: light)").matches;
  const root = document.documentElement;
  root.dataset.theme = theme === "auto" ? (light ? "light" : "dark") : theme;
  root.dataset.effects = effects ? "on" : "off";
  for (const listener of listeners) listener();
}

export function saveSettings(change: Partial<Stored>): void {
  localStorage.setItem(KEY, JSON.stringify({ ...read(), ...change }));
  applySettings();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Current look; `shown` is the theme in use when the choice is "auto". */
export function useSettings(): Stored & { shown: string } {
  const text = useSyncExternalStore(subscribe, () =>
    JSON.stringify({ ...read(), shown: document.documentElement.dataset.theme }),
  );
  return JSON.parse(text) as Stored & { shown: string };
}
