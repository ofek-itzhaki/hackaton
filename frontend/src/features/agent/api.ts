import { api, unwrap, type Schema } from "@/lib/api";
export const sendChat = (body: Schema["ChatRequest"]) =>
  unwrap(api.POST("/api/chat", { body }));
