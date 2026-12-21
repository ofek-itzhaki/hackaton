import { api, unwrap } from "@/lib/api";

/** The server's modes. demo is true only with DEMO=true. */
export const getHealth = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/health", { signal }));
export const getIncidents = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/incidents", { signal }));
export const getAlerts = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/incidents/{incident_id}/alerts", {
      params: { path: { incident_id } },
      signal,
    }),
  );
/** Every delivery that joined the incident, in the order it was received. */
export const getDeliveries = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/alerts", {
      params: { query: { incident_id, limit: 1000 } },
      signal,
    }),
  );
export const getReport = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/incidents/{incident_id}/report", {
      params: { path: { incident_id } },
      signal,
    }),
  );
export const getEvents = (run_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/investigations/{run_id}/events", {
      params: { path: { run_id } },
      signal,
    }),
  );
/** The tools the model called in one investigation, as stored. */
export const getToolCalls = (run_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/investigations/{run_id}/tool-calls", {
      params: { path: { run_id } },
      signal,
    }),
  );
export const startRun = (incident_id: string) =>
  unwrap(api.POST("/api/investigations", { body: { incident_id } }));
/** Sends the same webhook Grafana would. A new start time makes it a new call. */
export const simulateCall = (incident_id: string) =>
  unwrap(
    api.POST("/api/webhooks/grafana", {
      body: {
        alerts: [
          {
            fingerprint: "simulation-" + Date.now(),
            startsAt: new Date().toISOString(),
            status: "firing",
            labels: { incident_id },
          },
        ],
      },
    }),
  );
