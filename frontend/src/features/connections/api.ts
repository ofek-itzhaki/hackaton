import { api, unwrap, type Schema } from "@/lib/api";
export const listMonitoring = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/monitoring", { signal }));
export const listSites = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/datacenters", { signal }));
export const saveMonitoring = ({
  site,
  body,
}: {
  site: string;
  body: Schema["NewMonitoringServer"];
}) =>
  unwrap(
    api.PUT("/api/monitoring/{site}", { params: { path: { site } }, body }),
  );
export const removeMonitoring = (site: string) =>
  unwrap(api.DELETE("/api/monitoring/{site}", { params: { path: { site } } }));
export const checkMonitoring = (site: string) =>
  unwrap(
    api.POST("/api/monitoring/{site}/check", { params: { path: { site } } }),
  );
export const listComponents = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/components", { signal }));
export const connectComponent = ({
  component_id,
  body,
}: {
  component_id: string;
  body: Schema["NewConnection"];
}) =>
  unwrap(
    api.PUT("/api/components/{component_id}/connection", {
      params: { path: { component_id } },
      body,
    }),
  );
export const disconnectComponent = (component_id: string) =>
  unwrap(
    api.DELETE("/api/components/{component_id}/connection", {
      params: { path: { component_id } },
    }),
  );
