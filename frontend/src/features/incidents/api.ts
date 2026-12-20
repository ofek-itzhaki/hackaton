import { api, unwrap } from "@/lib/api";

export const getIncidents = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/incidents", { signal }));
export const getReport = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/incidents/{incident_id}/report", {
      params: { path: { incident_id } },
      signal,
    }),
  );
export const getRuns = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/incidents/{incident_id}/runs", {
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
export const startRun = (incident_id: string) =>
  unwrap(api.POST("/api/investigations", { body: { incident_id } }));
