import { api, unwrap, type Schema } from "@/lib/api";
export const sendChat = (body: Schema["ChatRequest"]) =>
  unwrap(api.POST("/api/chat", { body }));
export const askInfrastructure = (body: Schema["InfrastructureQuestion"]) =>
  unwrap(api.POST("/api/chat/infrastructure", { body }));
export const runNextCheck = (incident_id: string) =>
  unwrap(
    api.POST("/api/incidents/{incident_id}/next-check", {
      params: { path: { incident_id } },
    }),
  );
export const confirmSolved = ({
  incident_id,
  body,
}: {
  incident_id: string;
  body: Schema["Solved"];
}) =>
  unwrap(
    api.POST("/api/incidents/{incident_id}/solved", {
      params: { path: { incident_id } },
      body,
    }),
  );
