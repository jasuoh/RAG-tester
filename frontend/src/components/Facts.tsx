import { StatusIcon } from "./StatusIcon";

/** Short facts about this PC and the files on it. */
export function Facts({ items }: { items: { ok: boolean; name: string; text: string }[] }) {
  return (
    <ul>
      {items.map(({ ok, name, text }) => (
        <li key={name} className="grid grid-cols-[30px_1fr] py-2">
          <StatusIcon status={ok ? "pass" : "warn"} />
          <b className="font-semibold">{name}</b>
          <span className="col-start-2 text-[14.5px] text-mute">{text}</span>
        </li>
      ))}
    </ul>
  );
}
