import { queryOptions } from "@tanstack/react-query";
import * as requests from "./api";

export const incidentKeys = {
  all: ["incidents"] as const,
  list: () => [...incidentKeys.all, "list"] as const,
  report: (id: string) =>
    [...incidentKeys.all, "detail", id, "report"] as const,
  alerts: (id: string) =>
    [...incidentKeys.all, "detail", id, "alerts"] as const,
  deliveries: (id: string) =>
    [...incidentKeys.all, "detail", id, "deliveries"] as const,
  events: (run: string) => ["investigations", run, "events"] as const,
  toolCalls: (run: string) => ["investigations", run, "tool-calls"] as const,
};
export const incidentQueries = {
  // The modes only change when the server restarts.
  health: () =>
    queryOptions({
      queryKey: ["health"] as const,
      queryFn: ({ signal }) => requests.getHealth(signal),
      staleTime: Infinity,
    }),
  // The one source for the sidebar, the open incident and its latest run.
  // It is polled, so a new call shows up without a reload.
  list: () =>
    queryOptions({
      queryKey: incidentKeys.list(),
      queryFn: ({ signal }) => requests.getIncidents(signal),
      refetchInterval: 2000,
      staleTime: 0,
    }),
  alerts: (id: string) =>
    queryOptions({
      queryKey: incidentKeys.alerts(id),
      queryFn: ({ signal }) => requests.getAlerts(id, signal),
      refetchInterval: 4000,
    }),
  // Read once. useDeliveries keeps it current while the incident is open.
  deliveries: (id: string) =>
    queryOptions({
      queryKey: incidentKeys.deliveries(id),
      queryFn: ({ signal }) => requests.getDeliveries(id, signal),
      staleTime: Infinity,
      refetchOnWindowFocus: false,
    }),
  report: (id: string) =>
    queryOptions({
      queryKey: incidentKeys.report(id),
      queryFn: ({ signal }) => requests.getReport(id, signal),
      enabled: !!id,
    }),
  events: (run: string) =>
    queryOptions({
      queryKey: incidentKeys.events(run),
      queryFn: ({ signal }) => requests.getEvents(run, signal),
      enabled: !!run,
      // Completed streams are immutable. Re-read partial history when a chat reopens.
      staleTime: (q) =>
        q.state.data?.at(-1)?.type.match(/^investigation\.(completed|failed)$/)
          ? Infinity
          : 0,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),
  // Asked for a finished run only, whose stored calls no longer change.
  toolCalls: (run: string) =>
    queryOptions({
      queryKey: incidentKeys.toolCalls(run),
      queryFn: ({ signal }) => requests.getToolCalls(run, signal),
      enabled: !!run,
      staleTime: Infinity,
    }),
};
