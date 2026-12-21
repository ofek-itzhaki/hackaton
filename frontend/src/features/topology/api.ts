import { api, unwrap } from "@/lib/api";
export const getTopology = (incident_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/topology", { params: { query: { incident_id } }, signal }),
  );
export const getDevice = (
  incident_id: string,
  device_id: string,
  signal?: AbortSignal,
) =>
  unwrap(
    api.GET("/api/devices/{device_id}", {
      params: { path: { device_id }, query: { incident_id } },
      signal,
    }),
  );
export const getArchitecture = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/topology/architecture", { signal }));
