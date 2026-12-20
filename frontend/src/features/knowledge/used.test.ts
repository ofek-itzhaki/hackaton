import { expect, test } from "vitest";
import { collectUsed } from "./used";

const runbook = {
  id: "runbook",
  name: "runbook.md",
  scope: "global",
  size: 10,
  excerpt: "Compare optical readings",
};

test("a document cited by a check and by an answer is listed once", () => {
  const used = collectUsed([
    {
      title: "read_runbook",
      result: { section: 3, references: [runbook] },
      use: "Inspect the link",
    },
    { title: "runbook.md", result: runbook, use: "Do I need to travel?" },
  ]);
  expect(used.checks).toEqual([]);
  expect(used.documents).toHaveLength(1);
  expect(used.documents[0].uses).toEqual([
    "Inspect the link",
    "Do I need to travel?",
  ]);
});

test("measurements merge only when the result is the same", () => {
  const used = collectUsed([
    { title: "ontap_get", result: { volume_ms: 3 }, use: "Storage" },
    { title: "ontap_get", result: { volume_ms: 3 }, use: "Why NetApp?" },
    { title: "ontap_get", result: { volume_ms: null }, use: "Later" },
  ]);
  expect(used.checks.map((c) => c.uses)).toEqual([
    ["Storage", "Why NetApp?"],
    ["Later"],
  ]);
});

test("a lookup without a match is neither a document nor a measurement", () => {
  const result = { section: null, references: [] };
  const used = collectUsed([{ title: "read_runbook", result, use: "Next" }]);
  expect(used.documents).toEqual([]);
  expect(used.unmatched).toEqual(["Next"]);
  expect(used.checks).toEqual([]);
});
