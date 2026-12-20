import { queryOptions } from "@tanstack/react-query";
import { getSnapshot, getSources } from "./api";
export const integrationKeys = {
  snapshot: (incident: string) =>
    ["integrations", "snapshot", incident] as const,
};
export const integrationQueries = {
  list: () =>
    queryOptions({
      queryKey: ["integrations"],
      queryFn: ({ signal }) => getSources(signal),
    }),
  snapshot: (incident: string) =>
    queryOptions({
      queryKey: integrationKeys.snapshot(incident),
      queryFn: ({ signal }) => getSnapshot(incident, signal),
      enabled: !!incident,
    }),
};
