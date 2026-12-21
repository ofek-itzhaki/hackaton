import { useEffect, useRef } from "react";
import "boopface";
import { play } from "@/lib/sound";
import { caption, speechLayout, speechRenderer } from "./speech";
import { playFinale } from "./finale";
import { itinerary } from "./replay";
import { WARP_LANDED, WARP_MS, clearWarp, drawWarp, warpFace } from "./warp";

// Read actual rendered geometry only when the map moves or its layout changes.
function measure(dock, canvas, ha, telemetry) {
  const box = dock.getBoundingClientRect();
  const center = (r) => ({ x: r.left + r.width / 2, y: r.top + r.height / 2 });
  const small = box.width < 54;
  const home = { ...center(box), scale: box.width / 60, key: "home" };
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
    const pad = 30 * scale;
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
      speech: key === "home" ? null : caption(key, phase, ha, telemetry),
      point: points[key] ?? home,
    })),
  };
}

// One trip between two stops, always as particles.
function travel({ home }, from, to, elapsed) {
  const still = Math.hypot(to.x - from.x, to.y - from.y) < 1;
  const duration = still ? 0 : WARP_MS;
  const t = still ? 1 : Math.min(1, Math.max(0, elapsed / WARP_MS));
  const face = warpFace(t);
  const { x, y, scale } = face.arrived ? to : from;
  return {
    duration,
    moving: t < 1,
    warp: t < 1 ? { from, to, t, face } : null,
    spot: { x, y, scale },
    transform: "translate3d(" + (x - home.x) + "px," + (y - home.y) + "px,0)",
    ring: "scale(" + scale * face.ring + ")",
  };
}

// A live run can skip stops, so each trip starts where Atlas really is and not
// at the previous stop of the recorded itinerary.
function depart(trail, key, home) {
  if (trail.key === key) return;
  trail.key = key;
  trail.from = trail.last ?? home;
  trail.since = performance.now();
}

function pose(geometry, now, trail) {
  const { home, beats } = geometry;
  let index = 0;
  while (index + 1 < beats.length && beats[index + 1].at <= now) index++;
  const beat = beats[index];
  depart(trail, beat.at, home);
  const trip = travel(geometry, trail.from, beat.point, now - beat.at);
  return {
    ...trip,
    target: beat.point,
    beat,
    arrive: beat.at + trip.duration * WARP_LANDED,
    next: beats[index + 1]?.at,
    away: beat.point !== home || trip.moving,
  };
}

// The run is over and its clock has stopped. Time the way back on its own.
function homecoming(geometry, now, trail) {
  const { home } = geometry;
  const current = pose(geometry, now, { ...trail, key: null });
  depart(trail, "home", home);
  const trip = travel(
    geometry,
    trail.from ?? home,
    home,
    performance.now() - trail.since,
  );
  return { ...current, ...trip, target: home, away: trip.moving };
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
  phase,
  paused,
  done,
  live,
  ha,
  telemetry,
}) {
  const dock = useRef();
  const avatar = useRef();
  const previous = useRef();
  const trail = useRef({ key: "home", from: null, last: null, since: 0 });
  useEffect(() => {
    avatar.current.setAttribute("skin", "2309");
    avatar.current.setAttribute("view", "3d");
  }, []);
  // Only a run that ends while it is on screen gets the finale.
  const watched = useRef(false);
  useEffect(() => {
    if (live) watched.current = true;
    else if (!done) watched.current = false;
    else if (watched.current) {
      watched.current = false;
      return playFinale(
        dock.current.querySelector(".atlas-finale"),
        dock.current,
      );
    }
  }, [live, done]);
  useEffect(() => {
    const slot = dock.current;
    const face = slot.querySelector(".atlas-flyer");
    const sparks = slot.querySelector(".atlas-warp");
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
      const current = (done ? homecoming : pose)(geometry, now, trail.current);
      const away = !reduced.matches && current.away;
      const { target, warp } = current;
      trail.current.last = reduced.matches ? geometry.home : current.spot;
      if (slot.dataset.target !== target.key) {
        // The first target is where Atlas starts, not a move.
        if (slot.dataset.target && !reduced.matches) play("move");
        slot.dataset.target = target.key;
      }
      if (slot.hasAttribute("data-away") !== away)
        slot.toggleAttribute("data-away", away);
      // Light up the target when Atlas gets there, not while it is in pieces.
      mark(warp && !warp.face.arrived && away ? null : target.el);
      // BoopFace sizes its 3D renderer from its screen bounds. Only scale the ring.
      face.style.transform = away ? current.transform : "";
      face.style.setProperty("--ring", current.ring);
      const jump = away ? warp : null;
      face.style.opacity = jump ? jump.face.opacity : "";
      face.style.filter = jump?.face.glow
        ? "brightness(" + (1 + jump.face.glow) + ")"
        : "";
      if (jump) drawWarp(sparks, jump.from, jump.to, jump.t);
      else clearWarp(sparks);
      const wake = speak(
        done ? { ...current, beat: { point: geometry.home } } : current,
        geometry,
        now,
        reduced.matches,
      );
      const { beat } = current;
      const found = beat.speech && now >= beat.reveal;
      const action = reduced.matches
        ? "idle"
        : expression(beat, found, chatAction, done);
      const reaction = [beat.at, action].join("/");
      // A chat that opens on a finished run starts calm.
      if (done && !previous.current) previous.current = reaction;
      if (previous.current !== reaction) {
        previous.current = reaction;
        const robot = avatar.current;
        robot.reset();
        if (action !== "idle") robot.play(action);
      }
      const tone = found ? beat.speech.tone : "checking";
      if (face.dataset.tone !== tone) face.dataset.tone = tone;
      // A live run waits at the end of a phase. The next phase draws again.
      if (done) {
        if (away) frame = requestAnimationFrame(draw);
        return;
      }
      if (paused || now >= clock.current.cap) return;
      if ((current.moving && !reduced.matches) || wake === "frame")
        frame = requestAnimationFrame(draw);
      else if (wake != null) timer = setTimeout(draw, Math.max(1, wake - now));
    }
    function refresh() {
      geometry = measure(slot, canvas, ha, telemetry);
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
      clearWarp(sparks);
      observer.disconnect();
      resize.disconnect();
      reduced.removeEventListener("change", refresh);
    };
  }, [ha, telemetry, clock, phase, paused, done, chatAction]);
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
          size="60"
          auto-sleep="0"
          petting="false"
          press-squeeze="false"
          antenna-drag="false"
          aria-hidden="true"
        />
      </div>
      <canvas className="atlas-warp" width="0" height="0" />
      <canvas className="atlas-warp atlas-finale" width="0" height="0" />
      <div className="atlas-speech" hidden>
        <div>
          <i />
          <span />
        </div>
      </div>
    </div>
  );
}
