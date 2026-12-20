import { queryOptions } from "@tanstack/react-query";
import * as requests from "./api";

export const incidentKeys = {
  all: ["incidents"] as const,
  datacenters: () => [...incidentKeys.all, "datacenters"] as const,
  list: (dc: string) => [...incidentKeys.all, "list", dc] as const,
  case: (id: string) => [...incidentKeys.all, "detail", id] as const,
  report: (id: string) => [...incidentKeys.case(id), "report"] as const,
  runs: (id: string) => [...incidentKeys.case(id), "runs"] as const,
  events: (run: string) => ["investigations", run, "events"] as const,
};
export const incidentQueries = {
  // Both lists are polled so a new alert shows up without a reload.
  datacenters: () =>
    queryOptions({
      queryKey: incidentKeys.datacenters(),
      queryFn: ({ signal }) => requests.getDatacenters(signal),
      refetchInterval: 4000,
      staleTime: 0,
    }),
  inDatacenter: (dc: string) =>
    queryOptions({
      queryKey: incidentKeys.list(dc),
      queryFn: ({ signal }) => requests.getIncidents(dc, signal),
      refetchInterval: 4000,
      staleTime: 0,
    }),
  detail: (id: string) =>
    queryOptions({
      queryKey: [...incidentKeys.case(id), "incident"] as const,
      queryFn: ({ signal }) => requests.getIncident(id, signal),
    }),
  report: (id: string) =>
    queryOptions({
      queryKey: incidentKeys.report(id),
      queryFn: ({ signal }) => requests.getReport(id, signal),
      enabled: !!id,
    }),
  runs: (id: string) =>
    queryOptions({
      queryKey: incidentKeys.runs(id),
      queryFn: ({ signal }) => requests.getRuns(id, signal),
      enabled: !!id,
      refetchInterval: 10000,
    }),
  events: (run: string) =>
    queryOptions({
      queryKey: incidentKeys.events(run),
      queryFn: ({ signal }) => requests.getEvents(run, signal),
      enabled: !!run,
      // Completed streams are immutable. Re-read partial history when a panel reopens.
      staleTime: (q) =>
        q.state.data?.at(-1)?.type.match(/^investigation\.(completed|failed)$/)
          ? Infinity
          : 0,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),
};
