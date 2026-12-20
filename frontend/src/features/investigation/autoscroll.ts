import { useEffect, useRef, type RefObject } from "react";

/** Close enough to the end that new messages should keep it there. */
export const isAtEnd = (
  el: Pick<HTMLElement, "scrollHeight" | "scrollTop" | "clientHeight">,
) => el.scrollHeight - el.scrollTop - el.clientHeight < 80;

/**
 * Glides the chat to new content. While `active`, growing content is followed
 * too. Scrolling up stops it, and returning to the end starts it again.
 */
export function useAutoScroll(
  ref: RefObject<HTMLElement | null>,
  active: boolean,
) {
  const state = useRef({ active, pinned: true, frame: 0 });
  state.current.active = active;

  function stop() {
    cancelAnimationFrame(state.current.frame);
    state.current.frame = 0;
  }
  function glide(to: "end" | "start") {
    const el = ref.current;
    if (!el) return;
    stop();
    state.current.pinned = to === "end";
    // The end is read on every frame, because the content may still be growing.
    const goal = () => (to === "end" ? el.scrollHeight - el.clientHeight : 0);
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      el.scrollTop = goal();
      return;
    }
    let at = el.scrollTop;
    let before = performance.now();
    const step = (now: number) => {
      const rest = goal() - at;
      at += rest * (1 - Math.exp(-(now - before) / 110));
      before = now;
      const arrived = Math.abs(goal() - at) < 0.6;
      el.scrollTop = arrived ? goal() : at;
      state.current.frame = arrived ? 0 : requestAnimationFrame(step);
    };
    state.current.frame = requestAnimationFrame(step);
  }

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let last = el.scrollTop;
    const settle = () => {
      const up = el.scrollTop < last;
      last = el.scrollTop;
      if (state.current.frame) return;
      // The first steps up are still near the end. They must not pin it again.
      const left = el.scrollHeight - el.scrollTop - el.clientHeight;
      state.current.pinned = up ? left < 2 : isAtEnd(el);
    };
    const takeOver = () => {
      stop();
      state.current.pinned = false;
    };
    const grown = new ResizeObserver(() => {
      const { active, pinned, frame } = state.current;
      if (active && pinned && !frame) glide("end");
    });
    const watch = () => {
      grown.disconnect();
      for (const child of el.children) grown.observe(child);
    };
    const children = new MutationObserver(watch);
    children.observe(el, { childList: true });
    watch();
    el.addEventListener("scroll", settle, { passive: true });
    el.addEventListener("wheel", takeOver, { passive: true });
    el.addEventListener("touchmove", takeOver, { passive: true });
    el.addEventListener("pointerdown", stop);
    return () => {
      stop();
      grown.disconnect();
      children.disconnect();
      el.removeEventListener("scroll", settle);
      el.removeEventListener("wheel", takeOver);
      el.removeEventListener("touchmove", takeOver);
      el.removeEventListener("pointerdown", stop);
    };
  }, []);

  /** Glide to the end, unless the reader has scrolled away from it. */
  const follow = () => {
    if (state.current.pinned) glide("end");
  };
  return { glide, follow, stop };
}
