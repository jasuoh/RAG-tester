import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "wouter";
import { Marquee } from "./Marquee";
import { Settings } from "./Settings";

export function Panel({ title, className = "", children }: { title?: string; className?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className={`panel px-5 py-5 md:px-6 ${className}`}>
      {title && <h2 className="mb-2.5 text-xl font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

const PRESS = "press inline-block rounded-lg px-5 py-2.5 text-[15px] font-semibold";

/** For links that look like the main button. */
export const BUTTON = `${PRESS} bg-button text-button-ink`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  quiet?: boolean;
}

export function Button({ quiet, className = "", ...rest }: ButtonProps) {
  return <button type="button" className={`${quiet ? `${PRESS} bg-selected text-ink` : BUTTON} disabled:opacity-50 ${className}`} {...rest} />;
}

interface PageProps {
  title?: ReactNode;
  /** Takes the place of the links in the bar. */
  note?: ReactNode;
  actions?: ReactNode;
  /** What lies behind the headline, and what follows it on the stage. */
  behind?: ReactNode;
  below?: ReactNode;
  children?: ReactNode;
}

const WIDTH = "mx-auto w-full max-w-[1880px] px-4 md:px-8";

const PAGES = [
  { href: "/", name: "Rehearse" },
  { href: "/history", name: "Past runs" },
];

export function Page({ title, note, actions, behind, below, children }: PageProps) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="stage bar z-30 md:sticky md:top-0">
        <div className={`${WIDTH} flex min-h-16 flex-wrap items-center gap-x-2 gap-y-1 py-2 sm:gap-x-6`}>
          <Link href="/" className="figure rounded-sm text-[22px]">
            Ragvex
          </Link>
          {note ?? (
            <nav aria-label="Pages" className="flex gap-1">
              {PAGES.map(({ href, name }) => (
                <Link key={href} href={href} className={(active) => `rounded-lg px-2 py-2 hover:bg-selected sm:px-3 ${actions && href === "/" ? "max-sm:hidden" : ""} ${active ? "text-ink" : "text-mute"}`}>
                  {name}
                </Link>
              ))}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-2">
            {actions}
            <Settings />
          </div>
        </div>
      </header>
      {title && (
        <section data-stage className="stage relative isolate overflow-hidden">
          {behind && <div className="wall absolute inset-0 -z-10">{behind}</div>}
          <div className={`${WIDTH} flex flex-col justify-end pb-7 ${behind ? "min-h-[clamp(300px,46dvh,560px)]" : "pt-6"}`}>
            <div aria-live="polite">
              <Marquee largest={behind ? 168 : 104}>{title}</Marquee>
            </div>
            {below}
          </div>
        </section>
      )}
      <main className={`${WIDTH} flex-1 pt-6 pb-12`}>{children}</main>
    </div>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="font-medium text-bad-ink">
      {children}
    </p>
  );
}
