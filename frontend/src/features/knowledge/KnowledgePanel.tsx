import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { knowledgeQueries } from "./queries";
import { useDocumentActions } from "./mutations";

export function KnowledgePanel({ id }: { id: string }) {
  const [local, setLocal] = useState(true);
  const [text, edit] = useState(""),
    [term, search] = useState("");
  const list = useQuery(knowledgeQueries.list());
  const matches = useQuery(knowledgeQueries.search(id, term));
  const { upload, remove } = useDocumentActions();
  const visible = list.data?.filter(
    (doc) => doc.scope === id || doc.scope === "global",
  );
  const error = list.error || matches.error || upload.error || remove.error;
  return (
    <div className="extension">
      <p>
        Atlas checks the current incident and shared documents for matching
        words. Mock search uses UTF-8 text.
      </p>
      <label className="field">
        New documents apply to
        <select
          value={local ? "case" : "global"}
          onChange={(e) => setLocal(e.target.value === "case")}
        >
          <option value="case">{id} only</option>
          <option value="global">All incidents</option>
        </select>
      </label>
      <label className="file">
        {upload.isPending ? "Uploading…" : "Upload context file"}
        <input
          aria-label="Upload context file"
          type="file"
          disabled={upload.isPending}
          accept=".txt,.md,.json,.csv"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) upload.mutate({ file, scope: local ? id : "global" });
            e.target.value = "";
          }}
        />
      </label>
      <small>TXT, Markdown, JSON or CSV · Up to 1 MiB</small>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          search(text.trim());
        }}
      >
        <input
          type="search"
          required
          minLength={2}
          maxLength={500}
          placeholder="Search documents"
          aria-label="Search documents"
          value={text}
          onChange={(e) => {
            edit(e.target.value);
            if (!e.target.value) search("");
          }}
        />
        <button>Search</button>
      </form>
      {error && <p role="alert">{error.message}</p>}
      {term && (
        <>
          <b>Matches for “{term}”</b>
          {matches.isFetching && <p>Searching…</p>}
          {matches.data?.length === 0 && <p>No matches.</p>}
          {matches.data?.map((d) => (
            <div className="doc" key={d.id}>
              <b>{d.name}</b>
              <p dir="auto">{d.excerpt}</p>
            </div>
          ))}
        </>
      )}
      <b>Available documents</b>
      {list.isPending && <p>Loading…</p>}
      {visible?.map((d) => (
        <div className="doc row" key={d.id}>
          <div>
            {d.name}
            <small>
              {d.scope} · {d.size} characters
            </small>
          </div>
          <button
            disabled={remove.isPending}
            aria-label={"Delete " + d.name}
            onClick={() => {
              if (confirm("Remove " + d.name + " from context?"))
                remove.mutate(d);
            }}
          >
            Delete
          </button>
        </div>
      ))}
    </div>
  );
}
