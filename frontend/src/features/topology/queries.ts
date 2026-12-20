import { queryOptions } from "@tanstack/react-query";
import { getTopology, getDevice } from "./api";
export const topologyQueries = {
  map: (incident: string) =>
    queryOptions({
      queryKey: ["topology", incident] as const,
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
