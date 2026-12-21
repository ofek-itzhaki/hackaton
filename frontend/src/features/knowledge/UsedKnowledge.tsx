import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty";
import { ToolCallCard } from "@/components/blocks/tool";
import type { Schema } from "@/lib/api";
import { incidentQueries } from "../incidents/queries";
import { toolName } from "../incidents/live";
import { collectUsed } from "./used";

/**
 * What the chat is based on: the documents and measurements Atlas cited, and
 * every other check of the finished review as it was stored. A check the
 * report cites is listed once, under what the report says about it.
 */
export function UsedKnowledge({
  evidence,
  run,
  onLibrary,
}: {
  evidence: (Schema["Evidence"] & { use: string })[];
  /** The finished investigation. Its stored checks are read, never run again. */
  run?: string;
  onLibrary: () => void;
}) {
  const calls = useQuery(incidentQueries.toolCalls(run ?? ""));
  const { documents, checks, unmatched, failed } = collectUsed(
    evidence,
    calls.data,
  );
  return (
    <div className="used">
      {documents.length + checks.length + unmatched.length + failed.length ===
        0 && (
        <EmptyState
          bare
          title="Nothing used yet"
          text="Documents and measurements appear here once Atlas uses them."
        />
      )}
      {documents.length + unmatched.length > 0 && (
        <section aria-labelledby="used-documents">
          <h3 id="used-documents">
            Documents <span>{documents.length}</span>
          </h3>
          {unmatched.length > 0 && (
            <p className="used-for">
              No matching document for <List items={unmatched} />
            </p>
          )}
          <ul>
            {documents.map((doc) => (
              <li key={doc.id + doc.excerpt} className="used-item">
                <b>
                  <bdi>{doc.name}</bdi>
                </b>
                <p dir="auto">{doc.excerpt}</p>
                <small className="used-for">
                  Used for <List items={doc.uses} />
                </small>
              </li>
            ))}
          </ul>
        </section>
      )}
      {checks.length > 0 && (
        <section aria-labelledby="used-checks">
          <h3 id="used-checks">
            Measurements <span>{checks.length}</span>
          </h3>
          <ul>
            {checks.map((check, i) => (
              <li key={check.title + i}>
                <ToolCallCard
                  name={check.title}
                  summary={check.uses[0]}
                  args={check.args}
                  result={check.result}
                  status="success"
                />
                {check.uses.length > 1 && (
                  <small className="used-for">
                    Also used for <List items={check.uses.slice(1)} />
                  </small>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      {failed.length > 0 && (
        <section aria-labelledby="used-failed">
          <h3 id="used-failed">
            Not checked <span>{failed.length}</span>
          </h3>
          <ul>
            {failed.map((call, i) => (
              <li key={call.tool + i}>
                <ToolCallCard
                  name={call.tool}
                  summary={toolName(call.tool)}
                  args={call.args}
                  error={"Not checked · " + call.error}
                  status="error"
                  openOnError={false}
                />
              </li>
            ))}
          </ul>
        </section>
      )}
      <Button variant="secondary" onClick={onLibrary}>
        All documents
      </Button>
    </div>
  );
}

function List({ items }: { items: string[] }) {
  return items.map((item, i) => (
    <span key={item}>
      {i > 0 && " · "}
      <bdi>{item}</bdi>
    </span>
  ));
}
