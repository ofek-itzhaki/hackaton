import { expect, it } from "vitest";
import type { Schema } from "@/lib/api";
import { callKey, newCalls } from "./calls";

const incident = (id: string, opened_at: string, status = "open") =>
  ({ id, opened_at, status }) as Schema["Incident"];

it("treats a new or reopened incident as a call, oldest first", () => {
  const known = new Set([
    callKey(incident("A", "1")),
    callKey(incident("B", "1")),
  ]);
  const calls = newCalls(known, [
    incident("C", "3"),
    incident("B", "2"),
    incident("A", "1"),
    incident("D", "0", "resolved"),
  ]);
  expect(calls.map((c) => c.id)).toEqual(["B", "C"]);
});
