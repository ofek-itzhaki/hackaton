import { expect, test } from "vitest";
import { refreshWhilePending } from "./embedding";
import type { Schema } from "@/lib/api";

const doc = (embedding: Schema["Document"]["embedding"]) => ({
  id: embedding,
  name: "runbook.md",
  scope: "global",
  size: 10,
  sections: 2,
  embedding,
});

test("the list refreshes only while a document is being embedded", () => {
  expect(refreshWhilePending([doc("ready"), doc("pending")])).toBe(2000);
  expect(refreshWhilePending([doc("ready"), doc("failed")])).toBe(false);
  expect(refreshWhilePending([doc("not_embedded")])).toBe(false);
  expect(refreshWhilePending(undefined)).toBe(false);
});
