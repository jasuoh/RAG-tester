import { useEffect, useRef, useState } from "react";
import { saveSettings, type Theme, useSettings } from "../settings";

const LOOKS: [Theme, string][] = [
  ["auto", "Like the PC"],
  ["dark", "Dark"],
  ["light", "Light"],
  ["graphite", "Graphite"],
  ["silver", "Silver"],
  ["violet", "Violet"],
];

export function Settings() {
  const [open, setOpen] = useState(false);
  const { theme, effects } = useSettings();
  const menu = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const elsewhere = (event: Event) => {
      if (!menu.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", elsewhere);
    return () => document.removeEventListener("pointerdown", elsewhere);
  }, [open]);
  return (
    <div ref={menu} className="relative" onKeyDown={(event) => event.key === "Escape" && setOpen(false)}>
      <button
        type="button"
        aria-label="Settings"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="grid size-[42px] place-items-center rounded-full bg-selected"
      >
        <svg viewBox="0 0 20 20" className="size-5 fill-none stroke-ink stroke-[1.7]" strokeLinecap="round" aria-hidden>
          <path d="M3 6h7M14 6h3M3 14h3M10 14h7" />
          <circle cx="12" cy="6" r="2" />
          <circle cx="8" cy="14" r="2" />
        </svg>
      </button>
      {open && (
        <div className="glass solid menu absolute top-12 right-0 z-20 grid w-56 gap-1 p-4">
          <fieldset className="grid gap-1">
            <legend className="mb-1 font-semibold">Colours</legend>
            {LOOKS.map(([value, name]) => (
              <label key={value} className="flex items-center gap-2.5 py-1">
                <input type="radio" name="theme" className="size-4 accent-button" checked={theme === value} onChange={() => saveSettings({ theme: value })} />
                {name}
                {value !== "auto" && <span data-theme={value} aria-hidden className="swatch ml-auto h-5 w-9 rounded-full" />}
              </label>
            ))}
          </fieldset>
          <label className="mt-2 flex items-center gap-2.5 py-1">
            <input type="checkbox" aria-label="Effects" checked={effects} onChange={(event) => saveSettings({ effects: event.target.checked })} />
            <span>Glass and movement</span>
          </label>
        </div>
      )}
    </div>
  );
}
