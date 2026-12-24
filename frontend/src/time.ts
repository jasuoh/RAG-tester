import type { Section } from "./api/client";

interface Timed {
  startedAt: number;
  finishedAt?: number;
}

const took = ({ startedAt, finishedAt }: Timed, now: number) => (finishedAt ?? now) - startedAt;

/** Seconds spent in sections, without the pause before a rehearsal was continued. */
export const timeUsed = (sections: Record<string, Timed>, now: number) =>
  Object.values(sections).reduce((sum, section) => sum + took(section, now), 0);

/** Seconds still expected, from the time each section should take. */
export function timeLeft(planned: Section[], expected: Partial<Record<Section, number>>, sections: Record<string, Timed>, now: number): number {
  return planned.reduce((sum, name) => {
    const section = sections[name];
    if (section?.finishedAt !== undefined) return sum;
    return sum + Math.max(0, (expected[name] ?? 0) - (section ? took(section, now) : 0));
  }, 0);
}
