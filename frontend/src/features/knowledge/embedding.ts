import type { Schema } from "@/lib/api";

type State = Schema["Document"]["embedding"];

/** What each embedding state means to the person, and its badge tone. */
export const embeddingStates: Record<
  State,
  { label: string; tone: "atlas" | "success" | "danger" | "neutral" }
> = {
  pending: { label: "Embedding…", tone: "atlas" },
  ready: { label: "Embedded", tone: "success" },
  failed: { label: "Embedding failed", tone: "danger" },
  // Without a key the server searches this document by its words only.
  not_embedded: { label: "Not embedded", tone: "neutral" },
};

/** Ask again every two seconds while a document is still being embedded. */
export const refreshWhilePending = (docs?: Schema["Document"][]) =>
  docs?.some((d) => d.embedding === "pending") ? 2000 : false;
