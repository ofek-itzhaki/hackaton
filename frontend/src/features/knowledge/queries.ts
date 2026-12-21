import { queryOptions } from "@tanstack/react-query";
import { listDocuments, listSections, searchDocuments } from "./api";
import { refreshWhilePending } from "./embedding";
export const knowledgeKeys = {
  all: ["knowledge"] as const,
  list: () => [...knowledgeKeys.all, "documents"] as const,
  sections: (id: string) => [...knowledgeKeys.list(), id, "sections"] as const,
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
  sections: (id: string) =>
    queryOptions({
      queryKey: knowledgeKeys.sections(id),
      queryFn: ({ signal }) => listSections(id, signal),
    }),
  search: (scope: string, query: string) =>
    queryOptions({
      queryKey: knowledgeKeys.search(scope, query),
      queryFn: ({ signal }) => searchDocuments(scope, query, signal),
      enabled: query.trim().length >= 2,
      staleTime: 15000,
    }),
};
