import { useSyncExternalStore } from "react";

/** Whether speed is being measured. Only the live page knows, elsewhere it is undefined. */
let timing: boolean | undefined;
const listeners = new Set<() => void>();

/** Drawing would disturb a measurement, so everything that moves asks for this. */
export function setTiming(value: boolean | undefined): void {
  timing = value;
  document.documentElement.dataset.timing = value ? "on" : "off";
  for (const listener of listeners) listener();
}

export const restsNow = (running: boolean) => running && timing !== false;

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const useRests = (running: boolean) => useSyncExternalStore(subscribe, () => restsNow(running));
