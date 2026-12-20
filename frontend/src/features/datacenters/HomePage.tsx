import { useQuery } from "@tanstack/react-query";
import type { Schema } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { links } from "@/lib/route";
import { ago } from "@/lib/time";
import { incidentQueries } from "../incidents/queries";
import { AppBar } from "./AppBar";

const isRunning = (incident: Schema["Incident"]) =>
  incident.latest_run?.status === "running";

export function HomePage() {
  const list = useQuery(incidentQueries.datacenters());
  return (
    <>
      <AppBar />
      <main className="library-page dc-page">
        <div className="lib-wrap">
          <header className="lib-head">
            <div>
              <h1>Datacenters</h1>
            </div>
            <Button
              variant="secondary"
              onClick={() => (location.hash = links.library)}
            >
              Library
            </Button>
          </header>
          {list.error && <p role="alert">{list.error.message}</p>}
          {list.isPending && <p>Loading…</p>}
          <ul className="lib-grid dc-grid">
            {list.data?.map((dc, i) => (
              <DatacenterCard key={dc.id} dc={dc} index={i} />
            ))}
          </ul>
        </div>
      </main>
    </>
  );
}

function DatacenterCard({
  dc,
  index,
}: {
  dc: Schema["Datacenter"];
  index: number;
}) {
  const { alert } = dc;
  return (
    <li
      className="dc-item"
      data-tone={alert?.severity}
      style={{ animationDelay: index * 35 + "ms" }}
    >
      <div className="dc-slot" aria-live="polite">
        {alert && (
          <a
            key={alert.id}
            className="dc-alert"
            href={links.incident(alert.id)}
            title="Open this incident"
          >
            <i aria-hidden="true">!</i>
            <span>
              <b>{alert.title}</b>
              <small>
                {isRunning(alert) ? "Investigating" : "Fault"}
                {" · " + ago(alert.opened_at)}
              </small>
            </span>
          </a>
        )}
      </div>
      <a className="lib-card dc-card" href={links.datacenter(dc.id)}>
        <div className="lib-paper dc-racks" aria-hidden="true">
          {[0, 1, 2, 3].map((rack) => (
            <div key={rack}>
              {[0, 1, 2, 3, 4].map((unit) => (
                <i
                  key={unit}
                  data-fault={(alert && rack === 1 && unit === 2) || undefined}
                />
              ))}
            </div>
          ))}
        </div>
        <div className="lib-meta">
          <bdi>{dc.name}</bdi>
          <small>{dc.location}</small>
          <Badge
            size="md"
            tone={
              !alert
                ? "success"
                : alert.severity === "critical"
                  ? "danger"
                  : "warning"
            }
          >
            {dc.open_incidents === 0
              ? "Healthy"
              : dc.open_incidents === 1
                ? "1 incident"
                : dc.open_incidents + " incidents"}
          </Badge>
        </div>
      </a>
    </li>
  );
}
