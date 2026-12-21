import { queryOptions } from "@tanstack/react-query";
import { listDocuments, searchDocuments } from "./api";
import { refreshWhilePending } from "./embedding";
export const knowledgeKeys = {
  all: ["knowledge"] as const,
  list: () => [...knowledgeKeys.all, "documents"] as const,
  search: (scope: string, query: string) =>
    [...knowledgeKeys.all, "search", scope, query] as const,
};
export const knowledgeQueries = {
  list: () =>
    queryOptions({
      queryKey: knowledgeKeys.list(),
      queryFn: ({ signal }) => listDocuments(signal),
      refetchInterval: (query) => refreshWhilePending(query.state.data),
    }),
  search: (scope: string, query: string) =>
    queryOptions({
      queryKey: knowledgeKeys.search(scope, query),
      queryFn: ({ signal }) => searchDocuments(scope, query, signal),
      enabled: query.trim().length >= 2,
      staleTime: 15000,
    }),
};
