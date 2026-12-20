import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { integrationKeys } from "../integrations/queries";
import { topologyKeys } from "../topology/queries";
import { incidentKeys } from "./queries";
type EventRow = Schema["Event"];

export function mergeEvent(rows: EventRow[] = [], event: EventRow) {
  return rows.some((row) => row.seq === event.seq)
    ? rows
    : [...rows, event].sort((a, b) => a.seq - b.seq);
}
// Fetch the initial history first. SSE resumes at its last sequence number.
export function useRunStream(run: Schema["Run"] | undefined, ready: boolean) {
  const client = useQueryClient();
  const runId = run?.id,
    incident = run?.incident_id,
    active = run?.status === "running";
  useEffect(() => {
    if (!runId || !incident || !ready) return;
    const key = incidentKeys.events(runId);
    const rows = client.getQueryData<EventRow[]>(key);
    const measured = () => {
      for (const queryKey of [
        integrationKeys.snapshot(incident),
        topologyKeys.incident(incident),
      ])
        void client.invalidateQueries({ queryKey });
    };
    const refresh = () => {
      measured();
      return client.invalidateQueries({
        queryKey: incidentKeys.case(incident),
      });
    };
    const terminal = rows
      ?.at(-1)
      ?.type.match(/^investigation\.(completed|failed)$/);
    if (!active) {
      if (!terminal) void client.invalidateQueries({ queryKey: key });
      return;
    }
    if (terminal) {
      void refresh();
      return;
    }
    const es = new EventSource(
      "/api/investigations/" +
        encodeURIComponent(runId) +
        "/stream?after=" +
        (rows?.at(-1)?.seq ?? 0),
    );
    es.onmessage = (msg) => {
      const event = JSON.parse(msg.data) as EventRow;
      client.setQueryData<EventRow[]>(key, (old) => mergeEvent(old, event));
      // The first check starts right after the measurements are stored.
      if (event.type === "agent.thinking" && event.step === 0) measured();
      if (
        ["investigation.completed", "investigation.failed"].includes(event.type)
      ) {
        es.close();
        void refresh();
      }
    };
    es.onerror = () => {
      void client.invalidateQueries({ queryKey: incidentKeys.runs(incident) });
    };
    return () => es.close();
  }, [client, ready, runId, active, incident]);
}
