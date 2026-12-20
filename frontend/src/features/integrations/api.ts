import { api, unwrap } from "@/lib/api";
export const getSources = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/integrations", { signal }));
export const getSnapshot = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/incidents/{incident_id}/snapshot", {
      params: { path: { incident_id } },
      signal,
    }),
  );
