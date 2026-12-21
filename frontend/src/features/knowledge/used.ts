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
  args?: Record<string, unknown>;
  uses: string[];
};
/** A stored call that failed. It counts as not checked. */
export type FailedCheck = {
  tool: string;
  error: string;
  args: Record<string, unknown>;
};
export type Used = {
  documents: UsedDocument[];
  checks: UsedCheck[];
  /** What Atlas looked up in the documents without finding a match. */
  unmatched: string[];
  failed: FailedCheck[];
};

/** Why a stored check is listed when the report did not cite it. */
export const UNCITED = "Not cited in the report";

const isMatch = (value: unknown): value is Schema["Match"] => {
  const doc = value as Partial<Schema["Match"]> | null;
  return (
    typeof doc?.id === "string" &&
    typeof doc.name === "string" &&
    typeof doc.excerpt === "string"
  );
};
type Cited = { id: string; name: string; excerpt: string };
/** A passage of search_documents. */
const fromPassage = (value: unknown): Cited | null => {
  const p = value as Record<string, unknown> | null;
  return typeof p?.document_id === "string" &&
    typeof p.document === "string" &&
    typeof p.excerpt === "string"
    ? { id: p.document_id, name: p.document, excerpt: p.excerpt }
    : null;
};
/** A section that read_document_section returned whole. */
const fromSection = (value: Record<string, unknown>): Cited | null =>
  typeof value.document_id === "string" &&
  typeof value.heading === "string" &&
  typeof value.text === "string"
    ? { id: value.document_id, name: value.heading, excerpt: value.text }
    : null;
const note = (uses: string[], use: string) => {
  if (!uses.includes(use)) uses.push(use);
};
type Item = Schema["Evidence"] & {
  use: string;
  args?: Record<string, unknown>;
};
const keyOf = (title: string, result: unknown) =>
  title + "\n" + JSON.stringify(result);

/**
 * Splits cited evidence into documents and measurements, each listed once.
 * The stored calls of a finished review add what the report did not cite, and
 * the calls that failed. A placeholder finding of a station that was not
 * checked is not evidence.
 */
export function collectUsed(
  evidence: (Schema["Evidence"] & { use: string })[],
  calls: Schema["ToolCall"][] = [],
): Used {
  const documents = new Map<string, UsedDocument>();
  const checks = new Map<string, UsedCheck>();
  const unmatched: string[] = [];
  const cited = evidence.filter(
    ({ title, result }) => title || Object.keys(result).length,
  );
  const seen = new Set(cited.map((e) => keyOf(e.title, e.result)));
  const stored = calls.flatMap((call): Item[] =>
    call.result && !seen.has(keyOf(call.tool, call.result))
      ? [
          {
            title: call.tool,
            result: call.result,
            args: call.arguments,
            use: UNCITED,
          },
        ]
      : [],
  );
  for (const { title, result, use, args } of [...cited, ...stored] as Item[]) {
    const references = Array.isArray(result.references)
      ? result.references
      : null;
    const passages = Array.isArray(result.passages) ? result.passages : null;
    const lookup = references ?? passages;
    const docs: Cited[] = isMatch(result)
      ? [result]
      : passages
        ? passages.map(fromPassage).filter((d) => d !== null)
        : references
          ? references.filter(isMatch)
          : [fromSection(result)].filter((d) => d !== null);
    for (const { id, name, excerpt } of docs) {
      // One document can be cited for different passages.
      const key = id + "\n" + excerpt;
      const doc = documents.get(key) ?? { id, name, excerpt, uses: [] };
      documents.set(key, doc);
      note(doc.uses, use);
    }
    if (docs.length) continue;
    if (lookup) {
      note(unmatched, use);
      continue;
    }
    const key = keyOf(title, result);
    const check = checks.get(key) ?? { title, result, args, uses: [] };
    checks.set(key, check);
    note(check.uses, use);
  }
  return {
    documents: [...documents.values()],
    checks: [...checks.values()],
    unmatched,
    failed: calls.flatMap((call) =>
      call.result
        ? []
        : [
            {
              tool: call.tool,
              error: call.error ?? "No result",
              args: call.arguments,
            },
          ],
    ),
  };
}
