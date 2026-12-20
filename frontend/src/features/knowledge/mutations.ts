import { useMutation, useQueryClient } from "@tanstack/react-query";
import { knowledgeKeys } from "./queries";
import { incidentKeys } from "../incidents/queries";
import { uploadDocument, deleteDocument } from "./api";
import type { Schema } from "@/lib/api";

export function useDocumentActions() {
  const client = useQueryClient();
  async function refresh(scope: string) {
    await Promise.all([
      client.invalidateQueries({ queryKey: knowledgeKeys.all }),
      // A shared runbook can affect every report, but never the runs or the map.
      scope === "global"
        ? client.invalidateQueries({
            queryKey: incidentKeys.all,
            predicate: (q) => q.queryKey.at(-1) === "report",
          })
        : client.invalidateQueries({ queryKey: incidentKeys.report(scope) }),
    ]);
  }
  const upload = useMutation({
    mutationKey: ["knowledge", "upload"],
    mutationFn: uploadDocument,
    onSuccess: (doc) => refresh(doc.scope),
  });
  const remove = useMutation({
    mutationKey: ["knowledge", "delete"],
    mutationFn: (doc: Schema["Document"]) => deleteDocument(doc.id),
    onSuccess: (_, doc) => refresh(doc.scope),
  });
  return { upload, remove };
}
