import { useMutation, useQueryClient } from "@tanstack/react-query";
import { startRun } from "./api";
import { incidentKeys } from "./queries";
export function useStartRun() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["investigations", "start"],
    mutationFn: startRun,
    onSuccess: (run) =>
      client.invalidateQueries({
        queryKey: incidentKeys.runs(run.incident_id),
      }),
  });
}
