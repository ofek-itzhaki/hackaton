import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ToolCallCard } from "@/components/ui/tool";
import type { Used } from "./used";

/** What the chat is based on: the documents and measurements Atlas cited. */
export function UsedKnowledge({
  used: { documents, checks, unmatched },
  onLibrary,
}: {
  used: Used;
  onLibrary: () => void;
}) {
  return (
    <div className="used">
      {documents.length + checks.length + unmatched.length === 0 && (
        <EmptyState
          bare
          icon={null}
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
