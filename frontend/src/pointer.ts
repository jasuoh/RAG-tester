/** How far the light reaches, the same as in theme.css. */
const REACH = 220;

/** Lights the glass edges near the mouse.
 *
 * Bright copies of the edges lie in a small round window that moves with the mouse. That
 * only moves finished pictures, while a gradient in each panel would paint it all again. */
export function followPointer(): () => void {
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const light = document.createElement("div");
  light.className = "light";
  light.setAttribute("aria-hidden", "true");
  light.hidden = true;
  document.body.append(light);
  let x = 0;
  let y = 0;
  let request = 0;

  function shine() {
    request = 0;
    // Drawing would disturb a measurement.
    light.hidden = calm.matches || root.dataset.effects === "off" || root.dataset.timing === "on";
    if (light.hidden) return;
    const panels = [...document.querySelectorAll<HTMLElement>(".glass")].map((panel) => ({ panel, place: panel.getBoundingClientRect() }));
    const bar = panels.find(({ panel }) => panel.classList.contains("bar"));
    const near = panels.filter(({ place }) => Math.max(place.left - x, x - place.right, place.top - y, y - place.bottom) <= REACH);
    while (light.childElementCount < near.length) light.append(document.createElement("div"));
    light.style.translate = `${x - REACH}px ${y - REACH}px`;
    [...light.children].forEach((child, i) => {
      const ring = child as HTMLElement;
      ring.hidden = i >= near.length;
      if (ring.hidden) return;
      const { panel, place } = near[i]!;
      ring.style.translate = `${place.left - x + REACH}px ${place.top - y + REACH}px`;
      ring.style.width = `${place.width}px`;
      ring.style.height = `${place.height}px`;
      const covered = bar && !bar.panel.contains(panel) ? bar.place.bottom - place.top : 0;
      ring.style.clipPath = covered > 0 ? `inset(${covered}px 0 0)` : "";
    });
  }

  function move(event: PointerEvent) {
    if (event.pointerType === "touch") return;
    x = event.clientX;
    y = event.clientY;
    request ||= requestAnimationFrame(shine);
  }

  // The panels move away below the light. It comes back with the mouse.
  function scroll() {
    light.hidden = true;
  }

  addEventListener("pointermove", move, { passive: true });
  document.addEventListener("scroll", scroll, { passive: true, capture: true });
  return () => {
    removeEventListener("pointermove", move);
    document.removeEventListener("scroll", scroll, { capture: true });
    cancelAnimationFrame(request);
    light.remove();
  };
}
