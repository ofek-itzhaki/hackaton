import { api, unwrap } from "@/lib/api";
export const listDocuments = (signal?: AbortSignal) =>
  unwrap(api.GET("/api/knowledge/documents", { signal }));
export const listSections = (document_id: string, signal?: AbortSignal) =>
  unwrap(
    api.GET("/api/knowledge/documents/{document_id}/sections", {
      params: { path: { document_id } },
      signal,
    }),
  );
export const searchDocuments = (
  scope: string,
  query: string,
  signal?: AbortSignal,
) =>
  unwrap(api.POST("/api/knowledge/search", { body: { scope, query }, signal }));
export const deleteDocument = (document_id: string) =>
  unwrap(
    api.DELETE("/api/knowledge/documents/{document_id}", {
      params: { path: { document_id } },
    }),
  );
export const uploadDocument = ({
  file,
  scope,
}: {
  file: File;
  scope: string;
}) =>
  unwrap(
    api.POST("/api/knowledge/documents", {
      body: { file, scope },
      bodySerializer: () => {
        const form = new FormData();
        form.set("file", file);
        form.set("scope", scope);
        return form;
      },
    }),
  );
