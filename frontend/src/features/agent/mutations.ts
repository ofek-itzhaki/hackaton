import { useMutation, useQueryClient } from "@tanstack/react-query";
import { incidentKeys } from "../incidents/queries";
import { knowledgeKeys } from "../knowledge/queries";
import {
  askInfrastructure,
  confirmSolved,
  runNextCheck,
  sendChat,
} from "./api";
export const useAskAtlas = () =>
  useMutation({ mutationKey: ["agent", "chat"], mutationFn: sendChat });
export const useAskInfrastructure = () =>
  useMutation({
    mutationKey: ["agent", "infrastructure"],
    mutationFn: askInfrastructure,
  });
export const useRunNextCheck = () =>
  useMutation({
    mutationKey: ["agent", "next-check"],
    mutationFn: runNextCheck,
  });
/** A person confirms the report solved the fault. It becomes a shared document. */
export function useConfirmSolved() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["agent", "solved"],
    mutationFn: confirmSolved,
    // The new document, and the confirmed cause stored on this report.
    onSuccess: (_, { incident_id }) =>
      Promise.all([
        client.invalidateQueries({ queryKey: knowledgeKeys.all }),
        client.invalidateQueries({
          queryKey: incidentKeys.report(incident_id),
        }),
      ]),
  });
}
