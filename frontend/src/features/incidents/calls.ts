import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type { Schema } from "@/lib/api";
import { play } from "@/lib/sound";

type Incident = Schema["Incident"];
export type Call = {
  key: string;
  id: string;
  /**
   * ringing: the row slides in. away: Atlas is out picking it up.
   * greeting: Atlas is back and writes in the chat. Then the checks appear.
   */
  stage: "ringing" | "away" | "greeting";
};

/** An alert that fires again on a known incident is a new call. */
export const callKey = (i: Incident) => i.id + "@" + i.opened_at;

/** Open incidents that were not there before, oldest first. */
export const newCalls = (known: ReadonlySet<string>, list: Incident[]) =>
  list
    .filter((i) => i.status === "open" && !known.has(callKey(i)))
    .reverse()
    .map((i): Call => ({ key: callKey(i), id: i.id, stage: "ringing" }));

/** Calls that came in while the page was open. Atlas takes them one by one. */
export function useCalls(list: Incident[] | undefined, openId?: string) {
  const known = useRef<Set<string> | null>(null);
  const [queue, setQueue] = useState<Call[]>([]);
  // Before paint, so a new row never shows without its entrance.
  useLayoutEffect(() => {
    if (!list) return;
    // Whatever the first load holds is history, not a call.
    const fresh = known.current ? newCalls(known.current, list) : [];
    known.current ??= new Set();
    for (const i of list) known.current.add(callKey(i));
    if (!fresh.length) return;
    play("fault");
    setQueue((old) => [...old, ...fresh]);
  }, [list]);

  const call = queue[0];
  const stage = useCallback(
    (next: Call["stage"]) =>
      setQueue(([head, ...rest]) =>
        head ? [{ ...head, stage: next }, ...rest] : rest,
      ),
    [],
  );
  // Named, so a late caller cannot drop the next call in line.
  const finish = useCallback(
    (key: string) =>
      setQueue((old) => (old[0]?.key === key ? old.slice(1) : old)),
    [],
  );
  // Leaving the chat skips the greeting.
  const left =
    call?.stage === "greeting" && call.id !== openId ? call.key : undefined;
  useLayoutEffect(() => {
    if (left) finish(left);
  }, [left, finish]);
  return { call, queue, stage, finish };
}
