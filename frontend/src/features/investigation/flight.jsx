import { useEffect, useRef } from "react";
import "boopface";
import { caption, speechLayout, speechRenderer } from "./speech";
import { itinerary } from "./replay";

// Read actual rendered geometry only when the map moves or its layout changes.
function measure(dock, canvas, ha, telemetry, server) {
  const box = dock.getBoundingClientRect();
  const center = (r) => ({ x: r.left + r.width / 2, y: r.top + r.height / 2 });
  const small = box.width < 42;
  const home = { ...center(box), scale: box.width / 46, key: "home" };
  const layout = speechLayout(canvas);
  const { bounds } = layout;
  const scale = small ? 0.65 : 0.92;
  const points = { home };
  const put = (key, el, x, y) => {
    // A manually panned-off target should never float over unrelated controls.
    if (
      x < bounds.left ||
      x > bounds.right ||
      y < bounds.top ||
      y > bounds.bottom
    )
      return;
    const pad = 24 * scale;
    points[key] = {
      key,
      el,
      scale,
      x: Math.min(bounds.right - pad, Math.max(bounds.left + pad, x)),
      y: Math.min(bounds.bottom - pad, Math.max(bounds.top + pad, y)),
    };
  };
  for (const el of canvas.querySelectorAll("[data-equipment]")) {
    const r = el.getBoundingClientRect();
    put(el.dataset.equipment, el, r.right - 2, r.top + 1);
  }
  for (const el of canvas.querySelectorAll("[data-station]")) {
    const p = center(el.getBoundingClientRect());
    put("station-" + el.dataset.station, el, p.x + 38 * scale, p.y - 6 * scale);
  }
  for (const path of canvas.querySelectorAll("[data-link]")) {
    if (path.style.display === "none") continue;
    const key = path.dataset.link;
    const matrix = path.getScreenCTM();
    if (!matrix) continue;
    const fraction =
      {
        "route-1": 0.23,
        "route-2": 0.32,
        "route-3": 0.28,
        alternate: 0.68,
        cross: 0.68,
      }[key] ?? 0.5;
    const p = path
      .getPointAtLength(path.getTotalLength() * fraction)
      .matrixTransform(matrix);
    const vertical = key === "sync" || key === "recheck";
    put(
      key,
      path,
      p.x + (vertical ? 34 * scale : 0),
      p.y - (vertical ? 0 : 31 * scale),
    );
  }
  const rail = document.querySelector('[data-rail="4"]');
  const decision = rail.getBoundingClientRect();
  points.decision = {
    key: "decision",
    el: rail,
    scale,
    x: center(decision).x,
    y: decision.top - 21 * scale,
  };
  const schedule = itinerary(
    !!canvas.querySelector(".metro"),
    ha,
    canvas.querySelector('[data-link="backup"]')?.style.display !== "none",
  );
  return {
    home,
    layout,
    beats: schedule.map(({ at, key, phase, reveal }) => ({
      at,
      reveal,
      phase,
      speech:
        key === "home" ? null : caption(key, phase, ha, telemetry, server),
      point: points[key] ?? home,
    })),
  };
}

function pose({ home, beats }, now) {
  let index = 0;
  while (index + 1 < beats.length && beats[index + 1].at <= now) index++;
  const { point: to, at } = beats[index];
  const from = beats[index - 1]?.point ?? home;
  const dx = to.x - from.x,
    dy = to.y - from.y;
  const distance = Math.hypot(dx, dy);
  const duration = distance < 1 ? 0 : Math.min(980, 680 + distance * 0.38);
  const t = duration ? Math.min(1, Math.max(0, (now - at) / duration)) : 1;
  // An arcing hop, a short rebound and a soft squash on contact.
  const flight = Math.min(1, t / 0.72);
  const u = flight * flight * (3 - 2 * flight);
  const arc = Math.sin(Math.PI * flight);
  const landing = Math.max(0, (t - 0.72) / 0.28);
  const bounce = Math.sin(Math.PI * landing) * (1 - landing * 0.66);
  const squash =
    Math.sin(Math.PI * t) * Math.exp(-(((t - 0.72) / 0.065) ** 2)) * 0.15;
  const size = from.scale + (to.scale - from.scale) * u;
  const lift = Math.min(76, distance * 0.16) * arc + 12 * bounce;
  const x = from.x + dx * u - home.x + Math.sign(dx) * 4 * bounce;
  const y = Math.max(23 * size, from.y + dy * u - lift) - home.y;
  const scale = size * (1 + 0.1 * arc);
  return {
    target: to,
    beat: beats[index],
    arrive: at + duration * 0.55,
    moving: t < 1,
    next: beats[index + 1]?.at,
    away: to !== home || t < 1,
    transform: "translate3d(" + x + "px," + y + "px,0)",
    ring: "scale(" + scale * (1 + squash) + "," + scale * (1 - squash) + ")",
  };
}

// The same reveal time drives both the words and the expression. Avoid
// restarting a one-shot BoopFace action on every frame, pan or chat render.
function expression(beat, found, chatAction, done) {
  if (done) return chatAction === "idle" ? "affirm" : chatAction;
  if (!beat.speech) return chatAction;
  const { phase, speech } = beat;
  if (!found) {
    if (phase === 5 || chatAction === "think") return "think";
    return speech.tone === "info" ? "observe" : "inspect";
  }
  if (speech.tone === "issue") {
    if (phase === 0) return "surprise";
    if (phase === 1) return "failure";
    return "wary";
  }
  if (speech.tone === "info") return "ponder";
  if (
    phase === 5 ||
    (phase === 4 &&
      ["CP-02", "SW-01", "station-1", "station-2"].includes(beat.point.key))
  )
    return "success";
  return "affirm";
}

export function AtlasFlight({
  chatAction,
  clock,
  paused,
  done,
  ha,
  telemetry,
  server,
}) {
  const dock = useRef();
  const avatar = useRef();
  const previous = useRef();
  useEffect(() => {
    avatar.current.setAttribute("skin", "2309");
    avatar.current.setAttribute("view", "3d");
  }, []);
  useEffect(() => {
    const slot = dock.current;
    const face = slot.querySelector(".atlas-flyer");
    const speak = speechRenderer(slot.querySelector(".atlas-speech"));
    const canvas = document.querySelector(".canvas");
    const world = canvas.querySelector(".world");
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let geometry, highlight, frame, timer;
    function stop() {
      clearTimeout(timer);
      cancelAnimationFrame(frame);
    }
    function mark(el) {
      if (highlight === el) return;
      highlight?.removeAttribute("data-inspecting");
      highlight = el;
      el?.setAttribute("data-inspecting", "");
    }
    function draw() {
      stop();
      const now = clock.current.read();
      const current = pose(geometry, now);
      const away = !done && !reduced.matches && current.away;
      const target = done ? geometry.home : current.target;
      if (slot.dataset.target !== target.key) slot.dataset.target = target.key;
      if (slot.hasAttribute("data-away") !== away)
        slot.toggleAttribute("data-away", away);
      mark(target.el);
      // BoopFace sizes its 3D renderer from its screen bounds. Only scale the ring.
      face.style.transform = away ? current.transform : "";
      face.style.setProperty("--ring", current.ring);
      const wake = speak(current, geometry, now, reduced.matches);
      const { beat } = current;
      const found = beat.speech && now >= beat.reveal;
      const action = reduced.matches
        ? "idle"
        : expression(beat, found, chatAction, done);
      const reaction = [beat.at, action].join("/");
      if (previous.current !== reaction) {
        previous.current = reaction;
        const robot = avatar.current;
        robot.reset();
        if (action !== "idle") robot.play(action);
      }
      const tone = found ? beat.speech.tone : "checking";
      if (face.dataset.tone !== tone) face.dataset.tone = tone;
      if (done || paused) return;
      if ((current.moving && !reduced.matches) || wake === "frame")
        frame = requestAnimationFrame(draw);
      else if (wake != null) timer = setTimeout(draw, Math.max(1, wake - now));
    }
    function refresh() {
      geometry = measure(slot, canvas, ha, telemetry, server);
      draw();
    }
    const resize = new ResizeObserver(refresh);
    for (const el of [slot, canvas, world]) resize.observe(el);
    const observer = new MutationObserver(refresh);
    observer.observe(canvas, {
      attributes: true,
      attributeFilter: ["data-reporting"],
    });
    observer.observe(world, {
      attributes: true,
      attributeFilter: ["style"],
      childList: true,
      subtree: true,
    });
    reduced.addEventListener("change", refresh);
    refresh();
    return () => {
      stop();
      mark(null);
      observer.disconnect();
      resize.disconnect();
      reduced.removeEventListener("change", refresh);
    };
  }, [ha, telemetry, server, clock, paused, done, chatAction]);
  return (
    <div className="atlas-dock" ref={dock} aria-hidden="true">
      <svg
        className="atlas-away"
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      >
        <circle cx="12" cy="12" r="8.5" />
        <path d="M12 3.5v3M3.5 12h3m11 0h3M12 17.5v3M12 12l6-6" />
        <circle cx="12" cy="12" r="2" fill="currentColor" />
      </svg>
      <div className="atlas-flyer">
        <boop-face
          ref={avatar}
          size="46"
          auto-sleep="0"
          petting="false"
          press-squeeze="false"
          antenna-drag="false"
          aria-hidden="true"
        />
      </div>
      <div className="atlas-speech" hidden>
        <div>
          <i />
          <span />
        </div>
      </div>
    </div>
  );
}
