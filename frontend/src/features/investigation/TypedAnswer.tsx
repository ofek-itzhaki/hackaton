import { useEffect, useState } from "react";
import { direction } from "../knowledge/direction";
import { Mixed } from "../knowledge/Mixed";

const TICK = 28;
const EDGE = 14;

/**
 * Writes an answer out a few characters at a time, with a band of light on the
 * leading edge. The full text holds its space from the start, so nothing jumps.
 */
export function TypedAnswer({
  text,
  animate,
  onDone,
}: {
  text: string;
  animate: boolean;
  onDone: () => void;
}) {
  const [shown, setShown] = useState(() =>
    animate && !matchMedia("(prefers-reduced-motion: reduce)").matches
      ? 0
      : text.length,
  );
  const writing = shown < text.length;
  useEffect(() => {
    if (!writing) {
      if (animate) onDone();
      return;
    }
    // Long answers write faster, so no reply takes more than about 3 seconds.
    const step = Math.max(2, Math.ceil(text.length / (3000 / TICK)));
    const id = setInterval(
      () => setShown((n) => Math.min(text.length, n + step)),
      TICK,
    );
    return () => clearInterval(id);
  }, [writing]);
  if (!writing)
    return (
      <p dir={direction(text)}>
        <Mixed text={text} />
      </p>
    );
  const edge = Math.max(0, shown - EDGE);
  return (
    <p
      dir={direction(text)}
      className="typing"
      title="Click to show the full answer"
      onClick={() => setShown(text.length)}
    >
      {text.slice(0, edge)}
      <span className="type-edge">{text.slice(edge, shown)}</span>
      <span className="type-rest">{text.slice(shown)}</span>
    </p>
  );
}
