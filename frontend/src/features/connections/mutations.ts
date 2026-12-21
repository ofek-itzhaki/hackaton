import { useMutation, useQueryClient } from "@tanstack/react-query";
import { connectComponent, disconnectComponent } from "./api";
import { connectionKeys } from "./queries";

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
