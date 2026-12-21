import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, Pressable } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { useQuery } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { knowledgeQueries } from "./queries";
import { useDocumentActions } from "./mutations";
import { direction } from "./direction";
import { embeddingStates } from "./embedding";

type Filter = "all" | "case" | "global";

const kinds: Record<string, string> = {
  md: "Markdown",
  json: "JSON",
  csv: "CSV",
  txt: "Text",
};

/** What Atlas reads from one document: its sections, in order. */
function Sections({ id }: { id: string }) {
  const parts = useQuery(knowledgeQueries.sections(id));
  if (parts.isPending) return <p className="text-muted-foreground">Loading…</p>;
  if (parts.error) return <p role="alert">{parts.error.message}</p>;
  return parts.data.map((part) => (
    <section key={part.id} dir={direction(part.content)}>
      {part.heading && <h3 className="font-semibold">{part.heading}</h3>}
      <p className="whitespace-pre-wrap text-muted-foreground">
        {part.content}
      </p>
    </section>
  ));
}

/** The Library: every document Atlas can read, as a page of its own. */
export function KnowledgePanel({
  id,
  onBack,
}: {
  /** Without an incident the Library shows every document. */
  id?: string;
  onBack?: () => void;
}) {
  const [local, setLocal] = useState(Boolean(id));
  const [text, edit] = useState(""),
    [term, search] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  // The document that is open for reading.
  const [reading, setReading] = useState<Schema["Document"] | null>(null);
  // The search results that show their passage. One shows it only after a click.
  const [open, setOpen] = useState<string[]>([]);
  const toggle = (key: string) =>
    setOpen((keys) =>
      keys.includes(key) ? keys.filter((k) => k !== key) : [...keys, key],
    );
  const list = useQuery(knowledgeQueries.list());
  const matches = useQuery(knowledgeQueries.search(id ?? "global", term));
  const { upload, remove } = useDocumentActions();
  const visible = list.data?.filter(
    (doc) => !id || doc.scope === id || doc.scope === "global",
  );
  const shown = visible?.filter(
    (doc) =>
      filter === "all" || (filter === "global") === (doc.scope === "global"),
  );
  const count = (f: Filter) =>
    visible?.filter(
      (doc) => f === "all" || (f === "global") === (doc.scope === "global"),
    ).length ?? 0;
  const error = list.error || matches.error || upload.error || remove.error;
  const page = useRef<HTMLElement>(null);
  useEffect(() => {
    page.current?.focus({ preventScroll: true });
  }, []);
  return (
    <section
      ref={page}
      className="library-page"
      aria-labelledby="lib-title"
      tabIndex={-1}
      onKeyDown={(e) => {
        // Escape closes an open document first. Its dialog is a child of this section.
        if (e.key === "Escape" && onBack && !reading) onBack();
      }}
    >
      <div className="lib-wrap">
        {onBack && (
          <Button
            variant="ghost"
            size="sm"
            className="-ml-3 justify-self-start"
            onClick={onBack}
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M15 6l-6 6 6 6" />
            </svg>
            Back to investigation
          </Button>
        )}
        <header className="lib-head">
          <div>
            <h1 id="lib-title">Library</h1>
            <p>Documents Atlas can use.</p>
          </div>
          <form
            className="lib-search"
            onSubmit={(e) => {
              e.preventDefault();
              search(text.trim());
            }}
          >
            <svg
              aria-hidden="true"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
            >
              <circle cx="10" cy="10" r="6.5" />
              <path d="m15 15 6 6" />
            </svg>
            <Input
              bare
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
            <Button
              type="submit"
              size="sm"
              variant="secondary"
              className="rounded-full"
            >
              Search
            </Button>
          </form>
        </header>
        <div className="lib-bar">
          <SegmentedControl<Filter>
            aria-label="Show"
            value={filter}
            onChange={setFilter}
            options={[
              { value: "all", label: "All", count: count("all") },
              { value: "case", label: id ?? "Incidents", count: count("case") },
              { value: "global", label: "Shared", count: count("global") },
            ]}
          />
          {id && (
            <label className="lib-scope">
              New uploads apply to
              <NativeSelect
                size="sm"
                value={local ? "case" : "global"}
                onChange={(e) => setLocal(e.target.value === "case")}
              >
                <option value="case">{id} only</option>
                <option value="global">All incidents</option>
              </NativeSelect>
            </label>
          )}
        </div>
        {error && <p role="alert">{error.message}</p>}
        {term && (
          <section className="lib-matches" aria-live="polite">
            <h2>Matches for “{term}”</h2>
            {matches.isFetching && <p>Searching…</p>}
            {matches.data?.length === 0 && <p>No matches.</p>}
            <div className="lib-match-list">
              {matches.data?.map((d) => {
                const key = "match:" + (d.section ?? d.id);
                const expanded = open.includes(key);
                return (
                  <article key={key} className="relative">
                    <Pressable
                      className="block w-full text-start after:absolute after:inset-0 after:rounded-md"
                      aria-expanded={expanded}
                      onClick={() => toggle(key)}
                    >
                      {expanded ? (
                        <span
                          dir={direction(d.excerpt)}
                          className="block whitespace-pre-wrap text-muted-foreground"
                        >
                          {d.excerpt}
                        </span>
                      ) : (
                        <>
                          <bdi className="block">{d.name}</bdi>
                          {d.heading && (
                            <span
                              dir={direction(d.heading)}
                              className="block font-medium"
                            >
                              {d.heading}
                            </span>
                          )}
                        </>
                      )}
                    </Pressable>
                  </article>
                );
              })}
            </div>
          </section>
        )}
        {list.isPending && <p>Loading…</p>}
        <ul className="lib-grid">
          <li className="lib-card lib-upload">
            <label className="file">
              <span className="lib-plus" aria-hidden="true" />
              <b>{upload.isPending ? "Uploading…" : "Upload"}</b>
              <small>TXT, MD, JSON, CSV · 1 MiB</small>
              <Input
                bare
                aria-label="Upload context file"
                type="file"
                disabled={upload.isPending}
                accept=".txt,.md,.json,.csv"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file)
                    upload.mutate({ file, scope: local && id ? id : "global" });
                  e.target.value = "";
                }}
              />
            </label>
          </li>
          {shown?.map((d, i) => {
            const ext = d.name.split(".").pop()?.toLowerCase() ?? "";
            return (
              <li
                className="lib-card"
                key={d.id}
                data-kind={ext in kinds ? ext : "txt"}
                style={{ animationDelay: Math.min(i, 8) * 35 + "ms" }}
              >
                <div>
                  <Pressable
                    className="block w-full text-start"
                    aria-haspopup="dialog"
                    aria-label={"Read " + d.name}
                    onClick={() => setReading(d)}
                  >
                    <span className="lib-paper" aria-hidden="true">
                      <span>{(ext || "txt").toUpperCase()}</span>
                      <i />
                      <i />
                      <i />
                    </span>
                    <span className="lib-meta">
                      <bdi title={d.name}>{d.name}</bdi>
                      <small>
                        {kinds[ext] ?? "Text"} · {d.size.toLocaleString("en")}{" "}
                        chars · {d.sections}{" "}
                        {d.sections === 1 ? "section" : "sections"}
                      </small>
                      <span className="flex flex-wrap gap-1">
                        <Badge size="md">
                          {d.scope === "global" ? "Shared" : d.scope}
                        </Badge>
                        <Badge
                          size="md"
                          tone={embeddingStates[d.embedding].tone}
                          live={d.embedding === "pending"}
                        >
                          {embeddingStates[d.embedding].label}
                        </Badge>
                      </span>
                    </span>
                  </Pressable>
                </div>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  className="absolute right-2 bottom-2.5 hover:bg-destructive-soft hover:text-destructive"
                  disabled={remove.isPending}
                  aria-label={"Delete " + d.name}
                  title={"Delete " + d.name}
                  onClick={() => {
                    if (confirm("Remove " + d.name + " from context?"))
                      remove.mutate(d);
                  }}
                >
                  <svg
                    aria-hidden="true"
                    width="15"
                    height="15"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
                  </svg>
                </Button>
              </li>
            );
          })}
        </ul>
        <Dialog
          open={Boolean(reading)}
          onOpenChange={(next) => {
            if (!next) setReading(null);
          }}
        >
          {reading && (
            <DialogContent className="flex max-h-3/4 w-11/12 max-w-2xl flex-col duration-200">
              <DialogHeader>
                <DialogTitle>
                  <bdi>{reading.name}</bdi>
                </DialogTitle>
                <DialogDescription>
                  {reading.sections}{" "}
                  {reading.sections === 1 ? "section" : "sections"}, as Atlas
                  reads them.
                </DialogDescription>
              </DialogHeader>
              <div className="grid min-h-0 gap-3 overflow-y-auto wrap-anywhere">
                <Sections id={reading.id} />
              </div>
            </DialogContent>
          )}
        </Dialog>
        {shown?.length === 0 && (
          <p className="lib-empty">
            {filter === "all" ? "No documents yet." : "Nothing here yet."}
          </p>
        )}
      </div>
    </section>
  );
}
