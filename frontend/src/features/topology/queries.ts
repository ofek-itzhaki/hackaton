import { queryOptions } from "@tanstack/react-query";
import { getArchitecture, getTopology, getDevice } from "./api";
export const topologyKeys = {
  incident: (incident: string) => ["topology", incident] as const,
};
export const topologyQueries = {
  // The lab as designed. It changes only with a deploy, so it is never refetched.
  architecture: () =>
    queryOptions({
      queryKey: ["topology", "architecture"] as const,
      queryFn: ({ signal }) => getArchitecture(signal),
      staleTime: Infinity,
    }),
  map: (incident: string) =>
    queryOptions({
      queryKey: topologyKeys.incident(incident),
      queryFn: ({ signal }) => getTopology(incident, signal),
      enabled: !!incident,
    }),
  device: (incident: string, id: string) =>
    queryOptions({
      queryKey: ["topology", incident, "device", id] as const,
      queryFn: ({ signal }) => getDevice(incident, id, signal),
      enabled: !!incident && !!id,
    }),
};
