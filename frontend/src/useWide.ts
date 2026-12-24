import { useSyncExternalStore } from "react";

const query = () => (typeof matchMedia === "function" ? matchMedia("(min-width: 1280px)") : undefined);

function subscribe(listener: () => void): () => void {
  const media = query();
  media?.addEventListener("change", listener);
  return () => media?.removeEventListener("change", listener);
}

/** Tells whether there is room for a list and its details side by side. */
export const useWide = () => useSyncExternalStore(subscribe, () => query()?.matches ?? false);
