import { useMutation, useQueryClient } from "@tanstack/react-query";
import { simulateCall, startRun } from "./api";
import { incidentKeys } from "./queries";
export function useStartRun() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["investigations", "start"],
    mutationFn: startRun,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: incidentKeys.list() }),
  });
}
export function useSimulateCall() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["incidents", "simulate"],
    mutationFn: simulateCall,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: incidentKeys.list() }),
  });
}
