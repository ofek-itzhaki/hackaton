import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { incidentQueries } from "./queries";
import { useRunStream } from "./stream";

/** The stations of the map. A review may check one several times, or skip it. */
export const CHECKS = 5;
export type Check = {
  step: number;
  thought?: string;
  tool?: string;
  title?: string;
  detail?: string;
  done: boolean;
  failed?: boolean;
  /** A note about alerts that joined meanwhile. It stays, and no tool joins it. */
  note?: boolean;
};
export type LiveState = "idle" | "running" | "completed" | "failed";

/** What each read tool does, in words for the person on call. */
const TOOL_NAMES: Record<string, string> = {
  servers_compare_writes: "Comparing write latency",
  servers_get_status: "Reading server status",
  health_summary: "Checking gateway health",
  checkpoint_get_sync: "Checking gateway sync",
  checkpoint_get_denies: "Checking gateway denies",
  get_nd_fabric_network_analytics: "Checking switch errors",
  get_nd_unified_topology: "Reading the network map",
  cisco_get_transceiver: "Checking the optics",
  get_cpu_information: "Checking server load",
  get_volume_performance: "Checking storage latency",
  get_lifs: "Checking storage interfaces",
  get_network_ports: "Checking storage ports",
  get_lldp_neighbors: "Reading cabling neighbors",
  ontap_get: "Checking storage latency",
  read_runbook: "Reading the runbook",
  list_incident_alerts: "Reading the incident alerts",
  list_recent_alerts: "Reading recent alerts",
  read_samples: "Comparing before and during the fault",
  path_of_service: "Tracing the service path",
  neighbors_of_component: "Finding the parallel component",
  search_documents: "Searching the runbook",
  read_document_section: "Reading a runbook section",
  list_past_incidents: "Looking for past incidents",
  read_past_incident: "Reading a past incident",
  read_current_report: "Reading the earlier report",
};

// How the server starts the note it writes for alerts that joined meanwhile.
const ALERT_NOTE = ["התראה חדשה", "New alert"];

/** A readable name for a tool. A tool added later reads as its own name. */
export function toolName(tool: string) {
  const known = TOOL_NAMES[tool];
  if (known) return known;
  const words = tool.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * Folds the event log of one run into the checks shown in the chat, in the
 * order they happened. Two checks at one station are two checks.
 */
export function readChecks(events: Schema["Event"][] = []): Check[] {
  const checks: Check[] = [];
  for (const { type, step, label, detail, failed } of events) {
    if (step == null) continue;
    const last = checks.at(-1);
    // A thought that no tool has followed yet is still waiting for one.
    const open =
      last && !last.tool && !last.done && !last.note ? last : undefined;
    if (type === "agent.thinking") {
      // Every alert note stays, in order. Another thought replaces an open one.
      if (ALERT_NOTE.some((start) => label.startsWith(start)))
        checks.push({ step, thought: label, done: false, note: true });
      else if (open) Object.assign(open, { step, thought: label });
      else checks.push({ step, thought: label, done: false });
    }
    if (type === "tool.started") {
      if (open && open.step === step) open.tool = label;
      else checks.push({ step, tool: label, done: false });
    }
    if (type === "tool.completed") {
      // Results arrive in the order their tools started.
      const started = checks.find((c) => c.tool && !c.done);
      const check = started ?? { step, done: false };
      if (!started) checks.push(check);
      check.title = label;
      check.detail = detail ?? undefined;
      check.done = true;
      if (failed) check.failed = true;
    }
  }
  return checks;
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
