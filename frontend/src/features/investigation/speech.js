import { isSlow, ms, sampleAt } from "./measured";

function check(line, result, tone = "normal") {
  return { line, result, tone };
}

// These results describe the incident, then the later recovery sample. Anything
// that was not measured says so.
export function caption(key, phase, ha, telemetry) {
  const moment = sampleAt(telemetry, "1");
  const { s } = moment;
  const back = telemetry.marks?.recovery_s;
  const recovered = back == null ? null : sampleAt(telemetry, "2").s;
  const unknown = (line) => check(line, "Not measured", "info");
  const normal = recovered && ms(recovered.probe_a_ms);

  if (phase === 5)
    return check(
      "Writing the report",
      !recovered
        ? "Recovery not seen yet"
        : ha
          ? "Standby restored"
          : "Writes back to " + normal,
      recovered ? "normal" : "info",
    );
  if (phase === 4) {
    const later = (line, result) =>
      recovered ? check(line, result) : check(line, "Not seen yet", "info");
    if (ha)
      return {
        "CP-01": later("Still active?", "CP-01 stayed active"),
        sync: later("Is sync back?", "In sync at +" + back + " s"),
        "CP-02": later("Back on standby?", "CP-02 is ready"),
        recheck: later("Rechecking HA sync", "Sync restored"),
        "station-1": later("Is CP-02 ready?", "Back on standby"),
      }[key];
    return {
      "NA-01": peer(telemetry, "NA-01", "Checking port e0c"),
      "files-a": later("Rechecking Eth1/7", "No new CRC errors"),
      "SW-01": later("Still seeing errors?", "3 clean samples"),
      recheck: later("Rechecking Eth1/7", "No new CRC errors"),
      "station-2": later("Are writes normal?", "Back to " + normal),
    }[key];
  }
  const write = (line, value, path) =>
    value == null
      ? unknown(line)
      : check(
          line,
          value + " ms on path " + path,
          isSlow(value) ? "issue" : "normal",
        );
  const crc = (line, count, portDown) =>
    portDown
      ? check(line, "Port Eth1/7 is down", "issue")
      : count == null
        ? unknown(line)
        : count
          ? check(line, count + " new CRC errors", "issue")
          : check(line, "No new CRC errors");
  const ports = (line) => {
    const a = moment.errors || moment.portDown,
      b = moment.errorsB || moment.portDownB;
    if (a || b)
      return check(
        line,
        (moment.portDown || moment.portDownB ? "Port down on " : "Errors on ") +
          (a ? "SW-01" : "SW-02"),
        "issue",
      );
    if (moment.errors == null || moment.errorsB == null) return unknown(line);
    return check(line, "Both ports clean");
  };
  const gateway = (line, id, up) => {
    const state = s[id];
    if (state == null) return unknown(line);
    return state === "down"
      ? check(line, id + " is down", "issue")
      : check(line, up);
  };
  const sync = (line) =>
    s.sync == null
      ? unknown(line)
      : s.sync === "in_sync"
        ? check(line, "Gateways in sync")
        : check(line, "Sync unavailable", "issue");
  const lif = (line, node, name) => {
    const found = telemetry.interfaces.find((x) => x.current_node === node);
    if (!found) return unknown(line);
    return found.status === "up"
      ? check(line, name + " is up")
      : check(line, name + " is down", "issue");
  };
  const storage = (line) =>
    s.volume_ms == null
      ? unknown(line)
      : check(
          line,
          s.volume_ms + " ms internally",
          isSlow(s.volume_ms) ? "issue" : "normal",
        );
  const bothLifs = (line) => {
    const list = telemetry.interfaces;
    if (!list.length) return unknown(line);
    return list.every((x) => x.status === "up")
      ? check(line, "Both LIFs are up")
      : check(line, "A LIF is down", "issue");
  };
  const { probe_a_ms: a, probe_b_ms: b } = s;
  return {
    "files-a":
      phase === 0
        ? write("Timing writes on A", a, "A")
        : peer(telemetry, "SW-01", "Checking path A"),
    "files-b":
      phase === 0
        ? write("Timing writes on B", b, "B")
        : peer(telemetry, "SW-02", "Checking path B"),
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
    "CP-01": gateway("Is CP-01 active?", "CP-01", "CP-01 is " + s["CP-01"]),
    sync: sync("Checking HA sync"),
    "CP-02": gateway(
      "Standby ready?",
      "CP-02",
      s["CP-02"] === "standby" ? "CP-02 on standby" : "CP-02 is " + s["CP-02"],
    ),
    backup: check("Checking link B", "CP-02 to SW-02", "info"),
    alternate: check("Checking link A", "CP-02 to SW-01", "info"),
    "SW-02": crc("Checking CRCs", moment.errorsB, moment.portDownB),
    "SW-01": crc("Checking CRCs", moment.errors, moment.portDown),
    "NA-01": lif("Checking NA-01", "NA-01", "LIF A"),
    "NA-02": storage("Checking storage"),
    "station-0":
      a == null && b == null
        ? unknown("Comparing write times")
        : check(
            "Comparing write times",
            a === b
              ? "Both paths at " + a + " ms"
              : "A: " + ms(a) + " · B: " + ms(b),
            isSlow(a) || isSlow(b) ? "issue" : "normal",
          ),
    "route-1": gateway(
      "Checking roles",
      s["CP-02"] === "down" ? "CP-02" : "CP-01",
      "CP-01 is " + s["CP-01"],
    ),
    "station-1": sync("Are the gateways in sync?"),
    "route-2": ports("Comparing switch ports"),
    "station-2": crc(
      "Any new CRC errors?",
      moment.errors || moment.errorsB || moment.errors,
      moment.portDown || moment.portDownB,
    ),
    "route-3": bothLifs("Checking storage paths"),
    "station-3": storage("Is NetApp slow?"),
  }[key];
}
// Who is on the other end, as the device itself reported it.
function peer(telemetry, device, line) {
  const link = telemetry.lldp.find((x) => x.local === device);
  return check(
    line,
    link ? "Peer is " + link.neighbor : "Neighbor not reported",
    "info",
  );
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
