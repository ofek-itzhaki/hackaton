import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { play } from "@/lib/sound";
import { integrationKeys } from "../integrations/queries";
import { topologyKeys } from "../topology/queries";
import { incidentKeys, incidentQueries } from "./queries";
type EventRow = Schema["Event"];
type Delivery = Schema["StoredAlert"];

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
      return client.invalidateQueries({ queryKey: incidentKeys.all });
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
        play(event.type === "investigation.completed" ? "done" : "fail");
        es.close();
        void refresh();
      }
    };
    es.onerror = () => {
      void client.invalidateQueries({ queryKey: incidentKeys.list() });
    };
    return () => es.close();
  }, [client, ready, runId, incident, active]);
}

export function mergeDelivery(rows: Delivery[] = [], alert: Delivery) {
  return rows.some((row) => row.id === alert.id) ? rows : [...rows, alert];
}
// The alerts that join an incident, from its own stream. Fetch the history first;
// the stream continues after its last alert and the browser resumes with Last-Event-ID.
export function useAlertStream(incident: string, ready: boolean) {
  const client = useQueryClient();
  useEffect(() => {
    if (!ready) return;
    const key = incidentKeys.deliveries(incident);
    const last = client.getQueryData<Delivery[]>(key)?.at(-1)?.id;
    const es = new EventSource(
      "/api/incidents/" +
        encodeURIComponent(incident) +
        "/alerts/stream" +
        (last ? "?after=" + encodeURIComponent(last) : ""),
    );
    es.onmessage = (msg) => {
      const alert = JSON.parse(msg.data) as Delivery;
      const known = client
        .getQueryData<Delivery[]>(key)
        ?.some((row) => row.id === alert.id);
      if (!known) play("alert");
      client.setQueryData<Delivery[]>(key, (old) => mergeDelivery(old, alert));
      void client.invalidateQueries({
        queryKey: incidentKeys.alerts(incident),
      });
    };
    return () => es.close();
  }, [client, ready, incident]);
}

// The alerts of an incident, kept current for as long as the incident screen is open.
export function useDeliveries(incident: string) {
  const deliveries = useQuery(incidentQueries.deliveries(incident));
  useAlertStream(incident, deliveries.isSuccess);
  return deliveries;
}
