import { api, unwrap, type Schema } from "@/lib/api";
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
