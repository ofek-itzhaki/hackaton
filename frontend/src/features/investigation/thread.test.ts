import { expect, it } from "vitest";
import {
  deliver,
  isEngaged,
  newChatId,
  patchThread,
  readThread,
  sendQuestion,
  settle,
  wasAsked,
} from "./thread";

it("keeps the conversation of each incident apart", () => {
  patchThread("one", () => ({ draft: "Why?" }));
  patchThread("one", (old) => ({
    messages: [...old.messages, { q: "Why?", context: "one" }],
  }));
  expect(readThread("one")).toMatchObject({ draft: "Why?", asking: false });
  expect(readThread("one").messages).toHaveLength(1);
  expect(readThread("two").messages).toHaveLength(0);
  expect(isEngaged(readThread("one"))).toBe(true);
  expect(isEngaged(readThread("two"))).toBe(false);
});

it("delivers an answer to the chat that asked", async () => {
  const id = newChatId();
  await sendQuestion(
    id,
    "Any errors?",
    "Logs",
    Promise.resolve({ ans: "None.", sources: [] }),
  );
  expect(isEngaged(readThread(id))).toBe(true);
  deliver(id);
  deliver(id);
  expect(readThread(id).messages).toMatchObject([
    { q: "Any errors?" },
    { ans: "None.", fresh: true },
  ]);
  settle(id, 1);
  expect(readThread(id).messages[1]).toMatchObject({ fresh: false });
  expect(isEngaged(readThread(id))).toBe(false);
});

it("a failed check can run again, an answered one cannot", () => {
  const asked = { q: "Check it", context: "Next check" };
  const reply = { ans: "Done", context: "Next check" };
  const sources = [{ title: "tool", result: {} }];
  expect(wasAsked([], "Check it")).toBe(false);
  expect(wasAsked([asked], "Check it")).toBe(true);
  expect(wasAsked([asked, { ...reply, sources }], "Check it")).toBe(true);
  expect(wasAsked([asked, { ...reply, sources: [] }], "Check it")).toBe(false);
});
