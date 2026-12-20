import type { Schema } from "@/lib/api";

export type UsedDocument = {
  id: string;
  name: string;
  excerpt: string;
  uses: string[];
};
export type UsedCheck = {
  title: string;
  result: Record<string, unknown>;
  uses: string[];
};
export type Used = {
  documents: UsedDocument[];
  checks: UsedCheck[];
  /** What Atlas looked up in the documents without finding a match. */
  unmatched: string[];
};

const isMatch = (value: unknown): value is Schema["Match"] => {
  const doc = value as Partial<Schema["Match"]> | null;
  return (
    typeof doc?.id === "string" &&
    typeof doc.name === "string" &&
    typeof doc.excerpt === "string"
  );
};
const note = (uses: string[], use: string) => {
  if (!uses.includes(use)) uses.push(use);
};

/** Splits cited evidence into documents and measurements, each listed once. */
export function collectUsed(
  evidence: (Schema["Evidence"] & { use: string })[],
): Used {
  const documents = new Map<string, UsedDocument>();
  const checks = new Map<string, UsedCheck>();
  const unmatched: string[] = [];
  for (const { title, result, use } of evidence) {
    const lookup = Array.isArray(result.references) ? result.references : null;
    const cited = isMatch(result) ? [result] : (lookup ?? []).filter(isMatch);
    for (const { id, name, excerpt } of cited) {
      // One document can be cited for different passages.
      const key = id + "\n" + excerpt;
      const doc = documents.get(key) ?? { id, name, excerpt, uses: [] };
      documents.set(key, doc);
      note(doc.uses, use);
    }
    if (cited.length) continue;
    if (lookup) {
      note(unmatched, use);
      continue;
    }
    const key = title + "\n" + JSON.stringify(result);
    const check = checks.get(key) ?? { title, result, uses: [] };
    checks.set(key, check);
    note(check.uses, use);
  }
  return {
    documents: [...documents.values()],
    checks: [...checks.values()],
    unmatched,
  };
}
