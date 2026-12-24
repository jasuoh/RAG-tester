import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "wouter";
import { Settings } from "./Settings";

export function Panel({ title, className = "", children }: { title?: string; className?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className={`glass px-6 py-6 ${className}`}>
      {title && <h2 className="mb-2.5 text-lg font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  quiet?: boolean;
}

export function Button({ quiet, className = "", ...rest }: ButtonProps) {
  const look = quiet ? "bg-selected text-ink" : "bg-button text-button-ink";
  return <button type="button" className={`rounded-full px-5 py-2.5 text-[15px] font-semibold disabled:opacity-50 ${look} ${className}`} {...rest} />;
}

export function Page({ note, actions, children }: { note?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-[1880px] px-3.5 pt-4 pb-10 md:px-8 md:pt-5">
        <div className="scroll-edge max-md:hidden" aria-hidden />
        <header className="glass bar z-30 md:sticky md:top-3 mb-6 flex flex-wrap items-center gap-x-3.5 gap-y-2 py-2 pr-2 pl-5">
          <Link href="/" className="text-[17px] font-semibold">
            Ragvex
          </Link>
          {typeof note === "string" ? <span className="text-mute">{note}</span> : note}
          <div className="ml-auto flex items-center gap-2.5">
            {actions}
            <Settings />
          </div>
        </header>
        <main>{children}</main>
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
