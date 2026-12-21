import type { Schema } from "@/lib/api";

/**
 * A report that a person confirmed as solved is stored as a shared document.
 * Its name is the only link back to the report, so this file is the only place
 * that reads it. It mirrors `document_name` in backend/app/modules/agent/learning.py.
 */
const pattern = /^solved-(.+)-([0-9a-f]{32})\.md$/;

export type SolvedSource = { incident: string; run: string };

/** The incident and investigation a document was learned from, or null for any other document. */
export function solvedSource(name: string): SolvedSource | null {
  const match = pattern.exec(name);
  return match ? { incident: match[1], run: match[2] } : null;
}

/** The title to show instead of the file name. The incident comes first, so a narrow card still shows it. */
export const solvedTitle = (source: SolvedSource) =>
  source.incident + " · Solved fault";

/** The document a report was added to Knowledge as, if it is still there. */
export function solvedDocument(
  documents: Schema["Document"][] | undefined,
  report: Pick<Schema["Report"], "incident_id" | "run_id">,
): Schema["Document"] | undefined {
  if (!report.run_id) return undefined;
  return documents?.find((doc) => {
    const source = solvedSource(doc.name);
    return (
      doc.scope === "global" &&
      source?.incident === report.incident_id &&
      source.run === report.run_id
    );
  });
}
