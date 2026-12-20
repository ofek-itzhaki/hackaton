import { useQuery } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { links } from "@/lib/route";
import { ago } from "@/lib/time";
import { incidentQueries } from "../incidents/queries";
import { AppBar } from "./AppBar";

export function DatacenterPage({ id }: { id: string }) {
  const datacenters = useQuery(incidentQueries.datacenters());
  const list = useQuery(incidentQueries.inDatacenter(id));
  const dc = datacenters.data?.find((d) => d.id === id);
  const error = datacenters.error || list.error;
  const unknown = datacenters.isSuccess && !dc;
  return (
    <>
      <AppBar>
        <span aria-current="page">{id}</span>
      </AppBar>
      <main className="library-page dc-page">
        <div className="lib-wrap">
          <a className="lib-back" href={links.home}>
            ‹ Datacenters
          </a>
          <header className="lib-head">
            <div>
              <h1>{dc?.name ?? id}</h1>
              {unknown ? (
                <p>This datacenter does not exist.</p>
              ) : (
                dc && <p>{dc.location}</p>
              )}
            </div>
          </header>
          {error && <p role="alert">{error.message}</p>}
          {list.isPending && <p>Loading…</p>}
          {!unknown && list.data?.length === 0 && (
            <EmptyState title="No incidents" icon={null} />
          )}
          {!!list.data?.length && (
            <ul className="inc-list" aria-label="Recent incidents">
              {list.data.map((incident) => (
                <IncidentRow key={incident.id} incident={incident} />
              ))}
            </ul>
          )}
        </div>
      </main>
    </>
  );
}

function IncidentRow({ incident }: { incident: Schema["Incident"] }) {
  const state =
    incident.latest_run?.status === "running"
      ? "investigating"
      : incident.status;
  return (
    <li>
      <a href={links.incident(incident.id)} data-state={state}>
        <i
          className="inc-mark"
          data-tone={incident.severity}
          aria-hidden="true"
        >
          {state === "resolved" ? "✓" : "!"}
        </i>
        <span className="inc-text">
          <b>{incident.title}</b>
          <small>
            {incident.id} · {ago(incident.opened_at)}
          </small>
        </span>
        <Badge
          size="md"
          live={state === "investigating"}
          tone={
            state === "investigating"
              ? "purple"
              : state === "resolved"
                ? "success"
                : incident.severity === "critical"
                  ? "danger"
                  : "warning"
          }
        >
          {state === "investigating"
            ? "Investigating"
            : state === "open"
              ? "Open"
              : "Resolved"}
        </Badge>
        <span className="inc-go" aria-hidden="true">
          ›
        </span>
      </a>
    </li>
  );
}
