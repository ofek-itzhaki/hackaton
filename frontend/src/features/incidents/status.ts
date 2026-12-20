import type { Schema } from "@/lib/api";
import type { Call } from "./calls";

export type Status =
  "calling" | "running" | "failed" | "checked" | "resolved" | "waiting";

export const statusLabels: Record<Status, string> = {
  calling: "New call",
  running: "Investigating",
  failed: "Stopped",
  checked: "Checked",
  resolved: "Resolved",
  waiting: "Not checked",
};

/** What the sidebar says about an incident. Atlas at work comes first. */
export function readStatus(incident: Schema["Incident"], call?: Call): Status {
  if (call && call.stage !== "greeting") return "calling";
  const run = incident.latest_run?.status;
  if (run === "running") return "running";
  if (incident.status === "resolved") return "resolved";
  if (run === "failed") return "failed";
  return run === "completed" ? "checked" : "waiting";
}
