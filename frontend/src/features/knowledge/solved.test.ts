import { expect, test } from "vitest";
import { solvedDocument, solvedSource, solvedTitle } from "./solved";

const run = "0123456789abcdef0123456789abcdef";
const doc = (name: string, scope = "global") => ({
  id: name,
  name,
  scope,
  size: 10,
  sections: 2,
  embedding: "ready" as const,
});

test("a solved document names its incident and investigation", () => {
  const source = solvedSource(`solved-INC-0043-${run}.md`);
  expect(source).toEqual({ incident: "INC-0043", run });
  expect(source && solvedTitle(source)).toBe("INC-0043 · Solved fault");
});

test("other documents are not solved faults", () => {
  expect(solvedSource("runbook.md")).toBeNull();
  expect(solvedSource("solved-INC-0043.md")).toBeNull();
  expect(solvedSource(`solved-INC-0043-${run}.txt`)).toBeNull();
  expect(solvedSource(`solved--${run}.md`)).toBeNull();
});

test("a report finds the document it was added as, and only that one", () => {
  const other = "f".repeat(32);
  const docs = [
    doc("runbook.md"),
    doc(`solved-INC-0043-${other}.md`),
    doc(`solved-INC-0043-${run}.md`, "INC-0043"),
    doc(`solved-INC-0043-${run}.md`),
  ];
  const report = { incident_id: "INC-0043", run_id: run };
  expect(solvedDocument(docs, report)).toBe(docs[3]);
  expect(solvedDocument(docs, { ...report, incident_id: "INC-0044" })).toBe(
    undefined,
  );
  expect(solvedDocument(docs, { ...report, run_id: null })).toBe(undefined);
  expect(solvedDocument(undefined, report)).toBe(undefined);
});
