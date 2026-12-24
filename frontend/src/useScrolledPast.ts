import { type RefObject, useEffect, useState } from "react";

/** Tells whether an element has left the page at the top, under the bar. */
export function useScrolledPast(element: RefObject<HTMLElement | null>): boolean {
  const [past, setPast] = useState(false);
  useEffect(() => {
    // On a phone the bar scrolls away with the page.
    const phone = typeof matchMedia === "function" && !matchMedia("(min-width: 768px)").matches;
    if (!element.current || phone || typeof IntersectionObserver !== "function") return;
    const observer = new IntersectionObserver((entries) => setPast(!entries.at(-1)?.isIntersecting), { rootMargin: "-80px 0px 0px" });
    observer.observe(element.current);
    return () => observer.disconnect();
  }, [element]);
  return past;
}
