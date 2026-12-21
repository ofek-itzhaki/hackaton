import { queryOptions } from "@tanstack/react-query";
import { listComponents } from "./api";
export const connectionKeys = {
  components: () => ["components"] as const,
};
export const connectionQueries = {
  components: () =>
    queryOptions({
      queryKey: connectionKeys.components(),
      queryFn: ({ signal }) => listComponents(signal),
    }),
};
