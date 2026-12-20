import { queryOptions } from "@tanstack/react-query";
import { getSnapshot, getSources } from "./api";
export const integrationQueries = {
  list: () =>
    queryOptions({
      queryKey: ["integrations"],
      queryFn: ({ signal }) => getSources(signal),
    }),
  snapshot: (incident: string) =>
    queryOptions({
      queryKey: ["integrations", "snapshot", incident],
      queryFn: ({ signal }) => getSnapshot(incident, signal),
      enabled: !!incident,
    }),
};
