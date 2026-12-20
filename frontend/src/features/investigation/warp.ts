/**
 * How Atlas moves. It dissolves into particles, they glide to the target and
 * gather there. Every frame depends only on progress (0 to 1),
 * so the effect pauses, resumes and replays with the investigation clock.
 */
export type Spot = { x: number; y: number; scale: number };
export const WARP_MS = 640;
/** When Atlas is whole again and may speak. */
export const WARP_LANDED = 0.86;

const COUNT = 64;
const COLORS = ["#6d53f0", "#8f7bff", "#a99bff", "#c05cf0", "#57a8f5"];
const clamp = (n: number) => Math.min(1, Math.max(0, n));
const span = (t: number, from: number, to: number) =>
  clamp((t - from) / (to - from));
const easeOut = (t: number) => 1 - (1 - t) ** 3;
const launch = (t: number) =>
  t < 0.5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2;

// A repeatable scatter: the same burst every time, with no state to keep.
const noise = (i: number, salt: number) => {
  const n = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
  return n - Math.floor(n);
};
const grains = Array.from({ length: COUNT }, (_, i) => {
  // A sunflower disc fills the round face evenly.
  const radius = Math.sqrt((i + 0.5) / COUNT) * 21;
  const angle = i * 2.39996;
  return {
    x: Math.cos(angle) * radius,
    y: Math.sin(angle) * radius,
    heading: angle + (noise(i, 1) - 0.5) * 0.9,
    burst: 5 + noise(i, 2) * 15,
    delay: noise(i, 3) * 0.17,
    bend: (noise(i, 4) - 0.5) * 2,
    size: 0.7 + noise(i, 5) * 1.1,
    color: COLORS[Math.floor(noise(i, 6) * COLORS.length)],
  };
});

/** The face itself: it flares and vanishes, then appears at the target. */
export function warpFace(t: number) {
  const gone = span(t, 0.07, 0.18);
  const back = span(t, 0.74, WARP_LANDED);
  const arrived = t > 0.5;
  return {
    arrived,
    opacity: arrived ? back : 1 - gone,
    glow: arrived ? (1 - back) * 0.5 : span(t, 0, 0.14) * 0.5,
    ring: arrived
      ? 0.8 + 0.2 * easeOut(back) + Math.sin(span(t, 0.8, 1) * Math.PI) * 0.05
      : 1 - Math.sin(span(t, 0, 0.1) * Math.PI) * 0.08 - gone * 0.15,
  };
}

function ripple(ctx: CanvasRenderingContext2D, at: Spot, t: number) {
  if (t <= 0 || t >= 1) return;
  ctx.globalAlpha = (1 - t) * 0.3;
  ctx.lineWidth = 1.5 * (1 - t) + 0.3;
  ctx.strokeStyle = COLORS[1];
  ctx.beginPath();
  ctx.arc(at.x, at.y, (18 + 14 * easeOut(t)) * at.scale, 0, Math.PI * 2);
  ctx.stroke();
}

export function drawWarp(
  canvas: HTMLCanvasElement,
  from: Spot,
  to: Spot,
  t: number,
) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const ratio = Math.min(2, devicePixelRatio || 1);
  const width = Math.round(innerWidth * ratio);
  const height = Math.round(innerHeight * ratio);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, innerWidth, innerHeight);
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const distance = Math.hypot(dx, dy) || 1;
  const sway = Math.min(26, distance * 0.07);
  const visible = span(t, 0.06, 0.14) * (1 - span(t, 0.82, 0.96)) * 0.8;

  const place = (g: (typeof grains)[number], at: number) => {
    const u = launch(span(at, 0.16 + g.delay, 0.66 + g.delay));
    const out =
      easeOut(span(at, 0.07, 0.3)) * g.burst * (1 - u) ** 2 * from.scale;
    const scale = from.scale + (to.scale - from.scale) * u;
    const curve = Math.sin(Math.PI * u) * g.bend * sway;
    return {
      x:
        from.x +
        dx * u +
        g.x * scale +
        Math.cos(g.heading) * out -
        (dy / distance) * curve,
      y:
        from.y +
        dy * u +
        g.y * scale +
        Math.sin(g.heading) * out +
        (dx / distance) * curve,
    };
  };
  ctx.lineCap = "round";
  for (const g of grains) {
    const head = place(g, t);
    const tail = place(g, t - 0.014);
    ctx.globalAlpha = visible;
    ctx.strokeStyle = g.color;
    ctx.lineWidth = g.size * 2 * Math.max(from.scale, to.scale);
    ctx.beginPath();
    ctx.moveTo(tail.x, tail.y);
    // A zero-length line with round caps still draws a dot.
    ctx.lineTo(head.x + 0.01, head.y);
    ctx.stroke();
  }
  ripple(ctx, to, span(t, 0.76, 1));
  ctx.globalAlpha = 1;
}

export function clearWarp(canvas: HTMLCanvasElement) {
  // Releases the full-screen buffer between jumps.
  if (canvas.width) canvas.width = canvas.height = 0;
}
