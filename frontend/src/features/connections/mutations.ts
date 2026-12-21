import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  connectComponent,
  disconnectComponent,
  saveMonitoring,
  removeMonitoring,
  checkMonitoring,
} from "./api";
import { connectionKeys } from "./queries";

export function useMonitoringActions() {
  const client = useQueryClient();
  const refresh = () =>
    client.invalidateQueries({ queryKey: connectionKeys.monitoring() });
  const save = useMutation({
    mutationFn: saveMonitoring,
    onSuccess: refresh,
    gcTime: 0,
  });
  const remove = useMutation({
    mutationFn: removeMonitoring,
    onSuccess: refresh,
  });
  const check = useMutation({ mutationFn: checkMonitoring });
  return { save, remove, check };
}

export function useConnectionActions() {
  const client = useQueryClient();
  const refresh = () =>
    client.invalidateQueries({ queryKey: connectionKeys.components() });
  const connect = useMutation({
    mutationKey: ["components", "connect"],
    mutationFn: connectComponent,
    onSuccess: refresh,
  });
  const disconnect = useMutation({
    mutationKey: ["components", "disconnect"],
    mutationFn: disconnectComponent,
    onSuccess: refresh,
  });
  return { connect, disconnect };
}
