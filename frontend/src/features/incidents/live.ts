import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { incidentQueries } from "./queries";
import { useRunStream } from "./stream";

export const CHECKS = 5;
export type Check = {
  step: number;
  thought?: string;
  tool?: string;
  title?: string;
  detail?: string;
  done: boolean;
};
export type LiveState = "idle" | "running" | "completed" | "failed";

/** Folds the event log of one run into the checks shown in the chat. */
export function readChecks(events: Schema["Event"][] = []): Check[] {
  const checks = new Map<number, Check>();
  for (const { type, step, label, detail } of events) {
    if (step == null) continue;
    const check = checks.get(step) ?? { step, done: false };
    if (type === "agent.thinking") check.thought = label;
    if (type === "tool.started") check.tool = label;
    if (type === "tool.completed") {
      check.title = label;
      check.detail = detail ?? undefined;
      check.done = true;
    }
    checks.set(step, check);
  }
  return [...checks.values()].sort((a, b) => a.step - b.step);
}

/** The event log can end before the run list is read again, so check it first. */
export function readState(
  run?: Schema["Run"],
  events: Schema["Event"][] = [],
): LiveState {
  if (!run) return "idle";
  const last = events.at(-1)?.type;
  if (last === "investigation.completed") return "completed";
  if (last === "investigation.failed") return "failed";
  return run.status;
}

const CATCH_UP_MS = 650;

/**
 * The server starts checking as soon as an alert arrives, while Atlas is still
 * picking up the call. Hold the log until then, and release it step by step.
 */
function usePaced(rows: Schema["Event"][] | undefined, held: boolean) {
  const [shown, setShown] = useState(held ? 0 : Infinity);
  if (held && shown !== 0) setShown(0);
  const total = rows?.length ?? 0;
  const behind = !held && shown < Infinity;
  useEffect(() => {
    if (!behind) return;
    if (shown >= total && total > 0) return setShown(Infinity);
    const id = setTimeout(() => setShown((n) => n + 1), CATCH_UP_MS);
    return () => clearTimeout(id);
  }, [behind, shown, total]);
  return { visible: rows?.slice(0, shown), behind: held || behind };
}

/** The latest run of an incident. This is the only place that streams it. */
export function useInvestigation(incident: Schema["Incident"], held = false) {
  const run = incident.latest_run ?? undefined;
  const events = useQuery(incidentQueries.events(run?.id ?? ""));
  useRunStream(run, events.isSuccess && !events.isFetching);
  const { visible, behind } = usePaced(events.data, held);
  const checks = readChecks(visible);
  // Stay ready once opened. A new run loads its own log, and the screen must
  // not unmount meanwhile: that would drop the conversation.
  const [opened, setOpened] = useState(false);
  // A log cached halfway through a run is read again before it is shown.
  const partial =
    run?.status === "completed" &&
    events.isFetching &&
    events.data?.at(-1)?.type !== "investigation.completed";
  const loaded = !run || (!events.isPending && !partial);
  if (loaded && !opened) setOpened(true);
  return {
    run,
    checks,
    state: run && behind ? ("running" as const) : readState(run, visible),
    step: checks.at(-1)?.step ?? 0,
    ready: opened || loaded,
    error: events.error,
  };
}
export type Investigation = ReturnType<typeof useInvestigation>;
