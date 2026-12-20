/**
 * The moment a live investigation ends. Atlas lands in its dock and releases a
 * wave of light. Each device lights up in its own state as the wave passes it.
 */
export const FINALE_DELAY = 560;
const WAVE_MS = 1150;
const SPARK_MS = 950;
const GREEN = "#2fa37c";
const RED = "#ed755b";
const SPARKS = ["#6d53f0", "#8f7bff", "#c05cf0", "#2fa37c", "#6fd0ae"];
const TURN = Math.PI * 2;

/** Share of the wave's time at which it has covered this share of the way. */
export const reachedAt = (share: number) =>
  1 - Math.sqrt(1 - Math.min(1, Math.max(0, share)));
const covered = (t: number) => 1 - (1 - t) ** 2;

const middle = (el: Element) => {
  const r = el.getBoundingClientRect();
  return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
};

export function playFinale(canvas: HTMLCanvasElement, dock: Element) {
  const ctx = canvas.getContext("2d");
  if (!ctx || matchMedia("(prefers-reduced-motion: reduce)").matches)
    return () => {};
  const at = middle(dock);
  const reach = Math.hypot(
    Math.max(at.x, innerWidth - at.x),
    Math.max(at.y, innerHeight - at.y),
  );
  const ratio = Math.min(2, devicePixelRatio || 1);
  canvas.width = Math.round(innerWidth * ratio);
  canvas.height = Math.round(innerHeight * ratio);
  ctx.scale(ratio, ratio);

  const glows = [...document.querySelectorAll(".device .unit")].map((unit) => {
    const p = middle(unit);
    const share = Math.hypot(p.x - at.x, p.y - at.y) / reach;
    const color = unit.closest(".bad") ? RED : GREEN;
    return unit.animate(
      [
        { scale: 1, boxShadow: `0 0 0 0 ${color}00` },
        {
          scale: 1.09,
          boxShadow: `0 0 0 3px ${color}, 0 0 34px 6px ${color}66`,
          offset: 0.28,
        },
        { scale: 1, boxShadow: `0 0 0 14px ${color}00` },
      ],
      {
        duration: 720,
        delay: FINALE_DELAY + reachedAt(share) * WAVE_MS,
        easing: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
    );
  });

  const sparks = Array.from({ length: 34 }, (_, i) => {
    const angle = (i / 34) * TURN + Math.random() * 0.2;
    const speed = 34 + Math.random() * 62;
    return {
      dx: Math.cos(angle) * speed,
      dy: Math.sin(angle) * speed,
      size: 1.2 + Math.random() * 1.8,
      color: SPARKS[i % SPARKS.length],
    };
  });

  const start = performance.now() + FINALE_DELAY;
  let frame = requestAnimationFrame(draw);
  function draw() {
    const elapsed = performance.now() - start;
    if (elapsed >= WAVE_MS) return clear();
    frame = requestAnimationFrame(draw);
    if (!ctx || elapsed < 0) return;
    ctx.clearRect(0, 0, innerWidth, innerHeight);

    const t = elapsed / WAVE_MS;
    const radius = 20 + reach * covered(t);
    const width = 60 + 110 * t;
    const inner = Math.max(0, radius - width);
    const light = ctx.createRadialGradient(
      at.x,
      at.y,
      inner,
      at.x,
      at.y,
      radius,
    );
    light.addColorStop(0, "#6d53f000");
    light.addColorStop(0.55, "#8f7bff2e");
    light.addColorStop(0.9, "#2fa37c4d");
    light.addColorStop(1, "#2fa37c00");
    ctx.globalAlpha = (1 - t) ** 0.7;
    ctx.fillStyle = light;
    ctx.beginPath();
    ctx.arc(at.x, at.y, radius, 0, TURN);
    ctx.arc(at.x, at.y, inner, 0, TURN, true);
    ctx.fill();

    const s = Math.min(1, elapsed / SPARK_MS);
    const out = 1 - (1 - s) ** 3;
    for (const p of sparks) {
      ctx.globalAlpha = 1 - s * s;
      ctx.fillStyle = p.color;
      ctx.beginPath();
      ctx.arc(
        at.x + p.dx * out,
        at.y + p.dy * out + 26 * s * s,
        p.size * (1 - s * 0.6),
        0,
        TURN,
      );
      ctx.fill();
    }
  }
  function clear() {
    cancelAnimationFrame(frame);
    canvas.width = canvas.height = 0;
  }
  return () => {
    clear();
    for (const glow of glows) glow.cancel();
  };
}
