/** As far as the light in theme.css goes. */
const REACH = 420;

/** Puts the light where the mouse is, so that the glass edges near it shine. */
export function followPointer(): () => void {
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let x = 0;
  let y = 0;
  let request = 0;

  function shine() {
    request = 0;
    // Drawing would disturb a measurement.
    const off = calm.matches || root.dataset.effects === "off" || root.dataset.timing === "on";
    const panels = [...document.querySelectorAll<HTMLElement>(".glass")];
    const places = panels.map((panel) => panel.getBoundingClientRect());
    panels.forEach((panel, i) => {
      const { left, top, right, bottom } = places[i]!;
      const far = Math.max(left - x, x - right, top - y, y - bottom) > REACH;
      // Panels out of reach are not drawn again.
      panel.style.setProperty("--x", off || far ? "" : `${Math.round(x - left)}px`);
      panel.style.setProperty("--y", off || far ? "" : `${Math.round(y - top)}px`);
    });
  }

  function move(event: PointerEvent) {
    if (event.pointerType === "touch") return;
    x = event.clientX;
    y = event.clientY;
    request ||= requestAnimationFrame(shine);
  }

  addEventListener("pointermove", move, { passive: true });
  return () => {
    removeEventListener("pointermove", move);
    cancelAnimationFrame(request);
  };
}
