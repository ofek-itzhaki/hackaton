import { expect, test } from "vitest";
import { collectUsed, UNCITED } from "./used";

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

test("a station the model did not check is not a measurement", () => {
  const used = collectUsed([
    { title: "", result: {}, use: "Not checked" },
    { title: "ontap_get", result: { volume_ms: 3 }, use: "Storage" },
  ]);
  expect(used.checks.map((c) => c.title)).toEqual(["ontap_get"]);
});

test("passages the model searched are documents, with name and excerpt", () => {
  const passage = {
    document_id: "runbook",
    document: "runbook.md",
    excerpt: "Compare optical readings",
  };
  const used = collectUsed([
    {
      title: "search_documents",
      result: { note: "Data", passages: [passage] },
      use: "Inspect the link",
    },
    {
      title: "search_documents",
      result: { note: "Data", passages: [] },
      use: "Check the gateway",
    },
    {
      title: "read_document_section",
      result: { document_id: "runbook", heading: "Optics", text: "Clean it" },
      use: "Procedure",
    },
  ]);
  expect(used.checks).toEqual([]);
  expect(used.documents).toEqual([
    {
      id: "runbook",
      name: "runbook.md",
      excerpt: "Compare optical readings",
      uses: ["Inspect the link"],
    },
    { id: "runbook", name: "Optics", excerpt: "Clean it", uses: ["Procedure"] },
  ]);
  expect(used.unmatched).toEqual(["Check the gateway"]);
});

test("stored checks add what the report did not cite, and what failed", () => {
  const call = (seq: number, tool: string, result: object | null) => ({
    seq,
    tool,
    station: 2,
    called_at: "",
    arguments: { at_s: 120 },
    result: result as Record<string, unknown> | null,
    error: result ? null : "SW-09 rejected the request",
  });
  const used = collectUsed(
    [{ title: "probe", result: { crc: 180 }, use: "New CRC errors" }],
    [
      call(1, "probe", { crc: 180 }),
      call(2, "get_cpu_information", { cpu: 40 }),
      call(3, "get_nd_fabric", null),
    ],
  );
  // A cited check is listed once, under what the report says about it.
  expect(used.checks.map((c) => [c.title, c.uses])).toEqual([
    ["probe", ["New CRC errors"]],
    ["get_cpu_information", [UNCITED]],
  ]);
  expect(used.checks[1].args).toEqual({ at_s: 120 });
  expect(used.failed).toEqual([
    {
      tool: "get_nd_fabric",
      error: "SW-09 rejected the request",
      args: { at_s: 120 },
    },
  ]);
});
