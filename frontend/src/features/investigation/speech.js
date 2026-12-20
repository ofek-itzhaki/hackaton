function check(line, result, tone = "normal") {
  return { line, result, tone };
}

// These results describe the recorded incident, then the later recovery sample.
export function caption(key, phase, ha, telemetry, server) {
  const incident = telemetry.samples[ha ? 1 : 4],
    standby = incident,
    recovered = telemetry.samples.at(-1),
    writeA = incident.probe_a_ms,
    delta = incident.sw01_crc - telemetry.samples[ha ? 0 : 3].sw01_crc,
    latency = incident.volume_ms + " ms internally";

  if (phase === 5)
    return check(
      "Writing the report",
      ha ? "Standby restored" : "Writes back to 5 ms",
    );
  if (phase === 4) {
    if (ha)
      return {
        "CP-01": check("Still active?", "CP-01 stayed active"),
        sync: check("Is sync back?", "In sync at +" + recovered.t_s + " s"),
        "CP-02": check("Back on standby?", "CP-02 is ready"),
        recheck: check("Rechecking HA sync", "Sync restored"),
        "station-1": check("Is CP-02 ready?", "Back on standby"),
      }[key];
    return {
      "NA-01": check("Checking port e0c", "Peer is SW-01", "info"),
      "files-a": check("Rechecking Eth1/7", "No new CRC errors"),
      "SW-01": check("Still seeing errors?", "3 clean samples"),
      recheck: check("Rechecking Eth1/7", "No new CRC errors"),
      "station-2": check("Are writes normal?", "Back to 5 ms"),
    }[key];
  }
  const aTime = ha ? standby.probe_a_ms : writeA;
  const bTime = ha ? standby.probe_b_ms : incident.probe_b_ms;
  const aStatus = ha ? "normal" : "issue";
  const haStatus = ha ? "issue" : "normal";
  const errors = ha || server ? "No new CRC errors" : delta + " new CRC errors";
  return {
    "files-a":
      phase === 0
        ? check("Timing writes on A", aTime + " ms on path A", aStatus)
        : check("Checking path A", "Peer is NA-01", "info"),
    "files-b":
      phase === 0
        ? check("Timing writes on B", bTime + " ms on path B")
        : check("Checking path B", "Peer is NA-02", "info"),
    primary: check(
      phase === 0 ? "Tracing path A" : "Checking link A",
      "CP-01 to SW-01",
      "info",
    ),
    cross: check(
      phase === 0 ? "Tracing path B" : "Checking link B",
      "CP-01 to SW-02",
      "info",
    ),
    "CP-01": check("Is CP-01 active?", "CP-01 is active"),
    sync: check(
      "Checking HA sync",
      ha ? "Sync unavailable" : "Gateways in sync",
      haStatus,
    ),
    "CP-02": check(
      "Standby ready?",
      ha ? "CP-02 is down" : "CP-02 on standby",
      haStatus,
    ),
    backup: check("Checking link B", "CP-02 to SW-02", "info"),
    alternate: check("Checking link A", "CP-02 to SW-01", "info"),
    "SW-02": check("Checking CRCs", "No new CRC errors"),
    "SW-01": check("Checking CRCs", errors, server ? "normal" : aStatus),
    "NA-01": check("Checking NA-01", "LIF A is up"),
    "NA-02": check("Checking storage", latency),
    "station-0": check(
      "Comparing write times",
      ha ? "Both paths at 5 ms" : "A: " + aTime + " ms · B: " + bTime + " ms",
      aStatus,
    ),
    "route-1": check(
      "Checking roles",
      ha ? "CP-02 is down" : "CP-01 is active",
      haStatus,
    ),
    "station-1": check(
      "Are the gateways in sync?",
      ha ? "Sync unavailable" : "Gateways in sync",
      haStatus,
    ),
    "route-2": check(
      "Comparing switch ports",
      ha || server ? "Both ports clean" : "Errors on SW-01",
      server ? "normal" : aStatus,
    ),
    "station-2": check(
      "Any new CRC errors?",
      errors,
      server ? "normal" : aStatus,
    ),
    "route-3": check("Checking storage paths", "Both LIFs are up"),
    "station-3": check("Is NetApp slow?", latency),
  }[key];
}

// Pick a side that fits within the canvas and leaves device labels and controls readable.
export function speechLayout(canvas) {
  const obstacles = Array.from(
    canvas.querySelectorAll(
      ".device, .device strong, .device small, .pair, .faultLabel, .metro text, [data-station], .find-device, .mode, .tools, .map-options, .mapnote",
    ),
    (el) => el.getBoundingClientRect(),
  ).filter((r) => r.width && r.height);
  return { bounds: canvas.getBoundingClientRect(), obstacles };
}

function place(el, point, { home, layout }) {
  const { bounds, obstacles } = layout;
  const { x, y } = point;
  const w = el.offsetWidth,
    h = el.offsetHeight;
  const gap = point.scale * 24 + 10;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
  const left = clamp(x - w / 2, bounds.left + 6, bounds.right - w - 6);
  const pad = 3;
  const bottom = bounds.bottom - pad;
  const top = clamp(y - h / 2, bounds.top + 4, bottom - h);
  // Score the four sides first, then slide toward open space near the avatar.
  // An offset tail keeps the sentence clear of labels near the edge of the map.
  let best;
  const consider = (side, l, t, penalty) => {
    if (
      l < bounds.left + pad ||
      t < bounds.top + pad ||
      l + w > bounds.right - pad ||
      t + h > bottom
    )
      return;
    const horizontal = side === "left" || side === "right";
    const axis = horizontal ? y - t : x - l;
    const tip = clamp(axis, 12, (horizontal ? h : w) - 12);
    const overlap = obstacles.reduce(
      (sum, r) =>
        sum +
        Math.max(0, Math.min(l + w, r.right + 2) - Math.max(l, r.left - 2)) *
          Math.max(0, Math.min(t + h, r.bottom + 2) - Math.max(t, r.top - 2)),
      0,
    );
    const score = overlap * 100 + Math.abs(axis - tip) + penalty;
    if (!best || score < best.score) best = { l, t, side, tip, score };
  };
  for (const shift of [
    0, -6, 6, -12, 12, -18, 18, -24, 24, -30, 30, -36, 36, -42, 42, -48, 48,
    -54, 54, -60, 60,
  ]) {
    for (const extra of [0, -3, 6, 12, 18, 24, 30, 36]) {
      const d = gap + extra;
      const cost = Math.abs(shift) + Math.abs(extra) * 1.3;
      if (best && best.score <= cost) continue;
      consider("above", left + shift, y - d - h, cost);
      consider("right", x + d, top + shift, cost + 1);
      consider("left", x - d - w, top + shift, cost + 1);
      consider("below", left + shift, y + d, cost + 2);
    }
  }
  if (!best) return false;
  el.dataset.side = best.side;
  el.style.setProperty("--tip", best.tip + "px");
  el.style.transform =
    "translate3d(" + (best.l - home.x) + "px," + (best.t - home.y) + "px,0)";
  return true;
}

// Both messages use the same footprint. Only wake up when the next message
// is due or a frame of the typing, reveal or exit animation is needed.
export function speechRenderer(el) {
  let lastBeat, fits;
  const letters = el.querySelector("span");
  const body = letters.parentElement;
  return (current, geometry, now, reduced) => {
    const { beat, arrive, next } = current;
    const { speech, reveal } = beat;
    if (!speech || beat.point === geometry.home) {
      el.hidden = true;
      return next;
    }
    if (now < arrive && !reduced) {
      el.hidden = true;
      return arrive;
    }
    const { line, result, tone } = speech;
    if (lastBeat !== beat) {
      body.querySelector("i").dataset.line = line;
      body.dataset.result = result;
      letters.textContent = "";
      el.hidden = false;
      fits = place(el, beat.point, geometry);
      lastBeat = beat;
    }
    el.hidden = !fits;
    if (!fits) return next;
    const found = now >= reveal;
    const age = now - arrive;
    const progress = reduced ? 1 : Math.min(1, age / (line.length * 18));
    const visible = found
      ? result
      : line.slice(0, Math.max(1, Math.ceil(line.length * progress)));
    if (letters.textContent !== visible) letters.textContent = visible;
    el.toggleAttribute("data-writing", !found && progress < 1);
    const state = found ? tone : "checking";
    if (el.dataset.state !== state) el.dataset.state = state;
    const fade = next - 110;
    const alpha = reduced
      ? 1
      : Math.max(0, Math.min(1, age / 100, (next - now) / 110));
    const pop =
      found && !reduced
        ? Math.sin(Math.min(1, (now - reveal) / 210) * Math.PI) * 0.045
        : 0;
    el.style.opacity = String(alpha);
    el.style.setProperty("--pop", String(0.92 + 0.08 * alpha + pop));
    if (
      !reduced &&
      (progress < 1 ||
        alpha < 1 ||
        now >= fade ||
        (found && now < reveal + 210))
    )
      return "frame";
    if (!found) return reveal;
    return reduced ? next : fade;
  };
}
