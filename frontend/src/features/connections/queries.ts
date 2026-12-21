import { queryOptions } from "@tanstack/react-query";
import { listComponents, listMonitoring, listSites } from "./api";
export const connectionKeys = {
  monitoring: () => ["connections", "monitoring"] as const,
  components: () => ["components"] as const,
};
export const connectionQueries = {
  monitoring: () =>
    queryOptions({
      queryKey: connectionKeys.monitoring(),
      queryFn: ({ signal }) => listMonitoring(signal),
    }),
  sites: () =>
    queryOptions({
      queryKey: ["datacenters"],
      queryFn: ({ signal }) => listSites(signal),
    }),
  components: () =>
    queryOptions({
      queryKey: connectionKeys.components(),
      queryFn: ({ signal }) => listComponents(signal),
    }),
};
