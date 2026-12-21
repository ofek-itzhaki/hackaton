import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import type { Schema } from "@/lib/api";
import { links } from "@/lib/route";
import { ago } from "@/lib/time";
import { newChatId } from "../investigation/thread";
import { incidentQueries } from "../incidents/queries";
import { readStatus, statusLabels, type Status } from "../incidents/status";
import { knowledgeQueries } from "../knowledge/queries";

type Tone = "neutral" | "success" | "warning" | "danger" | "atlas";

const tones: Record<Status, Tone> = {
  calling: "atlas",
  running: "atlas",
  failed: "danger",
  checked: "success",
  resolved: "neutral",
  waiting: "warning",
};

const RECENT = 6;

/** When anything last happened to an incident, for "recent". */
const touched = (i: Schema["Incident"]) =>
  i.latest_run?.created_at ?? i.resolved_at ?? i.last_alert_at ?? i.opened_at;

function greeting(now: Date) {
  const hour = now.getHours();
  if (hour < 5) return "Good night";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

/** The first screen: what is open now, the latest reports and the Library. */
export function HomePage({ incidents }: { incidents?: Schema["Incident"][] }) {
  const now = new Date();
  const statuses = (incidents ?? []).map((i) => readStatus(i));
  const count = (s: Status) => statuses.filter((x) => x === s).length;
  const open = incidents?.filter((i) => i.status === "open").length ?? 0;
  const running = count("running");
  const recent = [...(incidents ?? [])]
    .sort((a, b) => touched(b).localeCompare(touched(a)))
    .slice(0, RECENT);

  return (
    <div className="h-(--page) overflow-y-auto bg-canvas">
      <div className="mx-auto flex max-w-5xl flex-col gap-8 px-5 py-8 sm:px-10 sm:py-12">
        <section className="relative overflow-hidden rounded-lg border border-border bg-linear-to-br from-atlas-soft via-background to-background px-6 py-8 sm:px-10 sm:py-10">
          <svg
            aria-hidden="true"
            className="pointer-events-none absolute -top-6 -right-8 hidden size-64 text-atlas-ring sm:block"
            viewBox="0 0 28 26"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.4"
          >
            <path d="M1 19 10 4h6L7 19m6 3L23 5m-2 17 5-9" />
          </svg>
          <div className="relative flex max-w-xl flex-col gap-3">
            <p className="text-2xs font-medium tracking-widest text-muted-foreground uppercase">
              {now.toLocaleDateString("en-GB", {
                weekday: "long",
                day: "numeric",
                month: "long",
              })}
            </p>
            <h1 className="font-display text-xl font-semibold text-balance">
              {greeting(now)}. {headline(incidents, open, running)}
            </h1>
            <p className="text-base text-muted-foreground">
              Relay reads every alert, investigates it with read-only checks and
              keeps one report per incident.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button onClick={() => (location.hash = links.chat(newChatId()))}>
                <svg
                  aria-hidden="true"
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                >
                  <path d="M12 5v14M5 12h14" />
                </svg>
                Ask Atlas
              </Button>
              <Button variant="secondary" asChild>
                <a href={links.library}>Open Library</a>
              </Button>
            </div>
          </div>
        </section>

        <section aria-label="Incidents by state">
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Open" value={incidents && open} tone="neutral" />
            <Stat
              label="Investigating"
              value={incidents && running}
              tone="atlas"
            />
            <Stat
              label="Checked"
              value={incidents && count("checked")}
              tone="success"
            />
            <Stat
              label="Resolved"
              value={incidents && count("resolved")}
              tone="neutral"
            />
          </ul>
        </section>

        <div className="grid grid-cols-1 gap-8 lg:grid-cols-5">
          <section className="flex min-w-0 flex-col gap-3 lg:col-span-3">
            <Heading title="Recent documents" note="Incident reports" />
            <Card className="gap-0 py-0">
              {!incidents ? (
                <Rows />
              ) : recent.length === 0 ? (
                <EmptyState
                  bare
                  title="No reports yet"
                  text="A report appears here once an alert opens an incident."
                />
              ) : (
                <ul className="divide-y divide-border">
                  {recent.map((incident) => (
                    <ReportRow key={incident.id} incident={incident} />
                  ))}
                </ul>
              )}
            </Card>
          </section>
          <section className="flex min-w-0 flex-col gap-3 lg:col-span-2">
            <Heading
              title="Library"
              note="What Atlas can read"
              more={{ href: links.library, label: "View all" }}
            />
            <LibraryList />
          </section>
        </div>
      </div>
    </div>
  );
}

function headline(
  incidents: Schema["Incident"][] | undefined,
  open: number,
  running: number,
) {
  if (!incidents) return "";
  if (open === 0) return "Everything is quiet.";
  const opened =
    open === 1 ? "One incident is open" : `${open} incidents are open`;
  return running ? `${opened}, and Atlas is on it.` : `${opened}.`;
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: number | undefined;
  tone: Tone;
}) {
  return (
    <li className="flex flex-col gap-2 rounded-md border border-border bg-background p-4">
      <Badge tone={tone} dot>
        {label}
      </Badge>
      {value === undefined ? (
        <Skeleton className="h-8 w-10" />
      ) : (
        <span className="font-display text-xl font-semibold tabular-nums">
          {value}
        </span>
      )}
    </li>
  );
}

function Heading({
  title,
  note,
  more,
}: {
  title: string;
  note: string;
  more?: { href: string; label: string };
}) {
  return (
    <div className="flex items-end justify-between gap-3">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{note}</p>
      </div>
      {more && (
        <Button variant="ghost" size="sm" asChild>
          <a href={more.href}>{more.label}</a>
        </Button>
      )}
    </div>
  );
}

function DocumentMark({ children }: { children?: React.ReactNode }) {
  return (
    <span
      aria-hidden="true"
      className="flex size-10 shrink-0 items-center justify-center rounded-sm border border-border bg-subtle text-muted-foreground"
    >
      {children ?? (
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinejoin="round"
        >
          <path d="M7 3h7l5 5v13H7z" />
          <path d="M14 3v5h5M10 13h6M10 17h4" />
        </svg>
      )}
    </span>
  );
}

function ReportRow({ incident }: { incident: Schema["Incident"] }) {
  const report = useQuery(incidentQueries.report(incident.id));
  const status = readStatus(incident);
  const findings = report.data?.findings.length ?? 0;
  const detail = [
    incident.id,
    incident.datacenter_id,
    report.data && findings > 0
      ? findings === 1
        ? "1 finding"
        : `${findings} findings`
      : null,
    ago(touched(incident)),
  ].filter(Boolean);
  return (
    <li>
      <a
        href={links.incident(incident.id)}
        className="flex items-center gap-3 px-4 py-3 transition-colors outline-none hover:bg-subtle focus-visible:bg-subtle focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
      >
        <DocumentMark />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-base font-medium">
            {incident.title}
          </span>
          <span className="truncate text-xs text-muted-foreground">
            {detail.join(" · ")}
          </span>
        </span>
        <Badge tone={tones[status]} dot>
          {statusLabels[status]}
        </Badge>
      </a>
    </li>
  );
}

function LibraryList() {
  const list = useQuery(knowledgeQueries.list());
  if (list.error)
    return (
      <Card className="items-center gap-2 px-4 text-center">
        <p role="alert" className="text-muted-foreground">
          The Library did not load.
        </p>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void list.refetch()}
        >
          Retry
        </Button>
      </Card>
    );
  if (!list.data)
    return (
      <Card className="gap-0 py-0">
        <Rows />
      </Card>
    );
  if (list.data.length === 0)
    return (
      <EmptyState
        title="The Library is empty"
        text="Upload runbooks and notes so Atlas can cite them."
      />
    );
  return (
    <Card className="gap-0 py-0">
      <ul className="divide-y divide-border">
        {list.data.slice(0, RECENT).map((doc) => {
          const kind = doc.name.split(".").pop()?.toUpperCase() ?? "";
          return (
            <li key={doc.id}>
              <a
                href={links.library}
                className="flex items-center gap-3 px-4 py-3 transition-colors outline-none hover:bg-subtle focus-visible:bg-subtle focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
              >
                <DocumentMark>
                  <span className="font-mono text-2xs font-medium">
                    {kind.slice(0, 4)}
                  </span>
                </DocumentMark>
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate text-base font-medium">
                    {doc.name}
                  </span>
                  <span className="truncate text-xs text-muted-foreground">
                    {doc.scope === "global" ? "Every incident" : doc.scope} ·{" "}
                    {size(doc.size)}
                  </span>
                </span>
              </a>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

function size(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  return `${Math.round(bytes / 1024)} KB`;
}

function Rows() {
  return (
    <ul aria-label="Loading" className="divide-y divide-border">
      {[0, 1, 2].map((n) => (
        <li key={n} className="flex items-center gap-3 px-4 py-3">
          <Skeleton className="size-10 rounded-sm" />
          <span className="flex flex-1 flex-col gap-2">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-3 w-1/3" />
          </span>
        </li>
      ))}
    </ul>
  );
}
