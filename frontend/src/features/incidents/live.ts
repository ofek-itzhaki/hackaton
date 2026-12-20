import { useState } from "react";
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

/** The latest run of an incident. This is the only place that streams it. */
export function useInvestigation(id: string) {
  const runs = useQuery({
    ...incidentQueries.runs(id),
    refetchInterval: 4000,
  });
  const run = runs.data?.[0];
  const events = useQuery(incidentQueries.events(run?.id ?? ""));
  useRunStream(run, events.isSuccess && !events.isFetching);
  const checks = readChecks(events.data);
  // Stay ready once opened. A new run loads its own log, and the screen must
  // not unmount meanwhile: that would drop the conversation.
  const [opened, setOpened] = useState(false);
  const loaded = !runs.isPending && (!run || !events.isPending);
  if (loaded && !opened) setOpened(true);
  return {
    run,
    checks,
    state: readState(run, events.data),
    step: checks.at(-1)?.step ?? 0,
    ready: opened || loaded,
    error: runs.error || events.error,
  };
}
export type Investigation = ReturnType<typeof useInvestigation>;
