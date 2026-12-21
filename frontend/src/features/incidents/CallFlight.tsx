import { useEffect, useRef, type HTMLAttributes } from "react";
import "boopface";
import {
  clearWarp,
  drawWarp,
  warpFace,
  type Spot,
} from "../investigation/warp";
import type { Call } from "./calls";

declare module "react" {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace JSX {
    interface IntrinsicElements {
      "boop-face": HTMLAttributes<HTMLElement> & Record<string, unknown>;
    }
  }
}

const ENTER_MS = 620;
const TRIP_MS = 820;
const READ_MS = 1500;
const GOT_IT_MS = 620;
const DOCK_WAIT_MS = 5000;
const FACE = 60;
const ROW_FACE = 34;

const spot = (el: Element | null | undefined, size: number): Spot | null => {
  const r = el?.getBoundingClientRect();
  if (!r?.width || r.right <= 0 || r.bottom <= 0 || r.top >= innerHeight)
    return null;
  return {
    x: r.x + r.width / 2,
    y: r.y + r.height / 2,
    scale: size / FACE,
  };
};

type Robot = HTMLElement & { reset(): void; play(action: string): void };

/**
 * Atlas leaves the chat, lands on the new row in the sidebar, reads the call
 * and flies back. The flyer inside the chat is hidden meanwhile, see
 * `[data-dispatched]` in panels.css.
 */
export function CallFlight({
  call,
  from,
  hasDock,
  onLeave,
  onRead,
  onBack,
}: {
  call: Call;
  /** The datacenter that is calling. */
  from: string;
  /** False while the Library covers the chat. Atlas then appears at the row. */
  hasDock: () => boolean;
  onLeave: () => void;
  /** The call was read. Returns the incident whose chat Atlas goes back to. */
  onRead: () => string | undefined;
  onBack: () => void;
}) {
  const layer = useRef<HTMLDivElement>(null);
  const actions = useRef({ hasDock, onLeave, onRead, onBack });
  useEffect(() => {
    actions.current = { hasDock, onLeave, onRead, onBack };
  });
  useEffect(() => {
    const root = layer.current!;
    const sparks = root.querySelector("canvas")!;
    const face = root.querySelector<HTMLElement>(".call-face")!;
    const robot = root.querySelector<Robot>("boop-face")!;
    robot.setAttribute("skin", "2309");
    robot.setAttribute("view", "3d");
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let alive = true;
    let frame = 0;
    let timer: ReturnType<typeof setTimeout>;

    const wait = (ms: number) =>
      new Promise<void>((done) => (timer = setTimeout(done, ms)));
    const put = (at: Spot, ring = 1, opacity = 1, glow = 0) => {
      face.style.transform = `translate3d(${at.x}px,${at.y}px,0)`;
      face.style.setProperty("--size", FACE * at.scale + "px");
      face.style.setProperty("--ring", String(ring));
      face.style.opacity = String(opacity);
      face.style.filter = glow ? `brightness(${1 + glow})` : "";
    };
    // The target is read on every frame, because the page may still be moving.
    const fly = (from: Spot, to: () => Spot) =>
      new Promise<void>((done) => {
        const start = performance.now();
        const draw = () => {
          const t = Math.min(1, (performance.now() - start) / TRIP_MS);
          const state = warpFace(t);
          const goal = to();
          put(
            state.arrived ? goal : from,
            state.ring,
            state.opacity,
            state.glow,
          );
          if (t < 1) {
            drawWarp(sparks, from, goal, t);
            frame = requestAnimationFrame(draw);
            return;
          }
          clearWarp(sparks);
          done();
        };
        draw();
      });
    const react = (action: string) => {
      robot.reset();
      robot.play(action);
    };
    const row = () =>
      document.querySelector(`[data-incident-row="${CSS.escape(call.id)}"]`);
    // In the drawer layout the list is closed, so the call rings at its button.
    const doorstep = () =>
      spot(row()?.querySelector(".chat-mark"), ROW_FACE) ??
      spot(document.querySelector(".menu-button"), ROW_FACE) ?? {
        x: 40,
        y: 40,
        scale: ROW_FACE / FACE,
      };
    const dockOf = (id?: string) =>
      id && actions.current.hasDock()
        ? document.querySelector(
            `main[data-incident="${CSS.escape(id)}"] .atlas-dock`,
          )
        : null;

    async function answer() {
      row()?.scrollIntoView({ block: "nearest" });
      if (reduced) {
        actions.current.onLeave();
        actions.current.onRead();
        actions.current.onBack();
        return;
      }
      await wait(ENTER_MS);
      if (!alive) return;
      // Atlas may be out on the map. Leave from where it really is.
      const start = actions.current.hasDock()
        ? spot(document.querySelector(".atlas-flyer"), FACE)
        : null;
      let at = doorstep();
      put(start ?? at, 1, 0);
      root.dataset.ready = "";
      actions.current.onLeave();
      react("observe");
      await fly(start ?? at, doorstep);
      if (!alive) return;
      at = doorstep();
      root.style.setProperty("--x", at.x + "px");
      root.style.setProperty("--y", at.y + "px");
      const box = row()?.getBoundingClientRect();
      const beside = box && box.right > 0;
      root.style.setProperty(
        "--bubble-x",
        (beside ? box.right + 18 : at.x + 32) + "px",
      );
      root.style.setProperty(
        "--bubble-y",
        (beside ? box.y + box.height / 2 : at.y) + "px",
      );
      root.dataset.step = "reading";
      react("inspect");
      await wait(READ_MS);
      if (!alive) return;
      root.dataset.step = "read";
      react("affirm");
      const target = actions.current.onRead();
      await wait(GOT_IT_MS);
      // The chat of the new incident may still be loading.
      const limit = performance.now() + DOCK_WAIT_MS;
      while (
        alive &&
        target &&
        actions.current.hasDock() &&
        !dockOf(target) &&
        performance.now() < limit
      )
        await wait(60);
      if (!alive) return;
      delete root.dataset.step;
      const home = () => spot(dockOf(target), FACE) ?? at;
      await fly(at, home);
      if (!alive) return;
      actions.current.onBack();
    }
    void answer();
    return () => {
      alive = false;
      clearTimeout(timer);
      cancelAnimationFrame(frame);
      clearWarp(sparks);
      delete root.dataset.ready;
      delete root.dataset.step;
    };
  }, [call.key, call.id]);
  return (
    <div className="call-flight" ref={layer} aria-hidden="true">
      <canvas width="0" height="0" />
      <div className="call-rings">
        <i />
        <i />
        <i />
      </div>
      <div className="call-face">
        <boop-face
          size="60"
          auto-sleep="0"
          petting="false"
          press-squeeze="false"
          antenna-drag="false"
        />
      </div>
      <div className="call-bubble">
        <span>{"Reading the call from " + from}</span>
        <b>Got it</b>
      </div>
    </div>
  );
}
