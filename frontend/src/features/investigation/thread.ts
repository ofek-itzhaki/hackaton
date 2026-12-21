import { useSyncExternalStore } from "react";
import type { Schema } from "@/lib/api";
import { play } from "@/lib/sound";

export type Message =
  | { q: string; context: string }
  | (Schema["Answer"] & { q?: undefined; context: string; fresh?: boolean });
export type Thread = {
  messages: Message[];
  draft: string;
  /** A question is with the server. */
  asking: boolean;
  /** The answer arrived and Atlas is about to write it. */
  pending: (Schema["Answer"] & { context: string }) | null;
  /** The run whose report the reader closed. It does not open by itself again. */
  closedReport?: string;
};
/** A chat about the infrastructure, outside any incident. */
export type Chat = { id: string; title: string; busy: boolean };

// Each incident keeps its own conversation while the page is open, so moving
// between chats loses neither a draft nor an answer that is still on its way.
const empty: Thread = { messages: [], draft: "", asking: false, pending: null };
const threads = new Map<string, Thread>();
const listeners = new Set<() => void>();
const CHAT = "chat-";
let chats: Chat[] = [];
let created = 0;
export const newChatId = () =>
  CHAT + Date.now().toString(36) + (created++).toString(36);

export const readThread = (id: string) => threads.get(id) ?? empty;
export function patchThread(
  id: string,
  change: (old: Thread) => Partial<Thread>,
) {
  const old = readThread(id);
  threads.set(id, { ...old, ...change(old) });
  if (id.startsWith(CHAT)) chats = listChats();
  for (const notify of listeners) notify();
}
// A chat is listed once something was asked. Newest first.
const listChats = () =>
  [...threads]
    .flatMap(([id, { messages, asking, pending }]): Chat[] => {
      const title = id.startsWith(CHAT) && messages[0]?.q;
      return title ? [{ id, title, busy: asking || !!pending }] : [];
    })
    .reverse();

/**
 * Adds the question and waits for its answer. The promise outlives the screen,
 * so the answer lands in its own chat even if another one is open by then.
 */
export async function sendQuestion(
  id: string,
  q: string,
  context: string,
  request: Promise<Schema["Answer"]>,
) {
  play("send");
  patchThread(id, (old) => ({
    draft: "",
    asking: true,
    messages: [...old.messages, { q, context }],
  }));
  try {
    const answer = await request;
    patchThread(id, () => ({ asking: false, pending: { ...answer, context } }));
  } catch (err) {
    const ans = err instanceof Error ? err.message : "Request failed";
    play("fail");
    patchThread(id, (old) => ({
      asking: false,
      messages: [...old.messages, { ans, sources: [], context }],
    }));
  }
}
/** Atlas starts writing the answer that arrived. */
export function deliver(id: string) {
  if (readThread(id).pending) play("reply");
  patchThread(id, ({ pending, messages }) =>
    pending
      ? { pending: null, messages: [...messages, { ...pending, fresh: true }] }
      : {},
  );
}
/** The answer at this position is fully written. */
export const settle = (id: string, index: number) =>
  patchThread(id, ({ messages }) => ({
    messages: messages.map((m, i) =>
      i === index && m.q === undefined ? { ...m, fresh: false } : m,
    ),
  }));

/** The reader is in the middle of something here. */
export const isEngaged = ({ draft, asking, pending }: Thread) =>
  !!draft.trim() || asking || !!pending;

/** This was asked here and is answered or on its way. A failure can be retried. */
export const wasAsked = (messages: Message[], question: string) =>
  messages.some((m, i) => {
    if (m.q !== question) return false;
    const reply = messages[i + 1];
    return !reply || (reply.q === undefined && reply.sources.length > 0);
  });

const subscribe = (notify: () => void) => {
  listeners.add(notify);
  return () => void listeners.delete(notify);
};
export const useThread = (id: string) =>
  useSyncExternalStore(subscribe, () => readThread(id));
const noChats: Chat[] = [];
export const useChats = () =>
  useSyncExternalStore(
    subscribe,
    () => chats,
    () => noChats,
  );
