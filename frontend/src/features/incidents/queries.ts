import { queryOptions } from "@tanstack/react-query";
import * as requests from "./api";

export const incidentKeys = {
  all: ["incidents"] as const,
  list: () => [...incidentKeys.all, "list"] as const,
  case: (id: string) => [...incidentKeys.all, "detail", id] as const,
  report: (id: string) => [...incidentKeys.case(id), "report"] as const,
  runs: (id: string) => [...incidentKeys.case(id), "runs"] as const,
  events: (run: string) => ["investigations", run, "events"] as const,
};
export const incidentQueries = {
  list: () =>
    queryOptions({
      queryKey: incidentKeys.list(),
      queryFn: ({ signal }) => requests.getIncidents(signal),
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
