import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { ago } from "@/lib/time";
import { incidentQueries } from "./queries";
import { useAlertStream } from "./stream";

/** Every alert that joined the incident, newest first, as the server stores it. */
export function IncidentEvents({ id }: { id: string }) {
  const deliveries = useQuery(incidentQueries.deliveries(id));
  useAlertStream(id, deliveries.isSuccess);
  if (deliveries.error) return <p role="alert">{deliveries.error.message}</p>;
  if (!deliveries.data) return <p>Loading events…</p>;
  const rows = [...deliveries.data].reverse();
  return (
    <section aria-label={"Events of " + id} className="grid gap-3">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium">
          {rows.length} {rows.length === 1 ? "event" : "events"} in {id}
        </p>
        <Badge tone="atlas" live>
          Live
        </Badge>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No events joined this incident yet. New ones appear here as they
          arrive.
        </p>
      ) : (
        <ol
          aria-label="Incident events"
          aria-live="polite"
          className="divide-y divide-border rounded-md border border-border bg-background"
        >
          {rows.map((alert) => (
            <li
              key={alert.id}
              className="flex items-start justify-between gap-3 px-4 py-3"
            >
              <div className="grid min-w-0 gap-1 text-sm wrap-anywhere">
                <div className="flex flex-wrap items-center gap-2">
                  <strong>{alert.labels.alertname || "Alert"}</strong>
                  {alert.component && (
                    <Badge shape="tag" tone="outline">
                      {alert.component}
                    </Badge>
                  )}
                  {alert.severity && <Badge>{alert.severity}</Badge>}
                </div>
                {(alert.labels.svc || alert.labels.port) && (
                  <p className="text-muted-foreground">
                    {[alert.labels.svc, alert.labels.port]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                )}
                <p className="text-xs text-muted-foreground">
                  {alert.confidence == null
                    ? "Opened or named this incident"
                    : "Joined with " +
                      Math.round(alert.confidence * 100) +
                      "% confidence" +
                      (alert.reason ? ": " + alert.reason : "")}
                </p>
                <time
                  className="text-xs text-muted-foreground"
                  dateTime={alert.received_at}
                  title={new Date(alert.received_at).toLocaleString()}
                >
                  Received {ago(alert.received_at)}
                </time>
              </div>
              <Badge
                tone={
                  alert.status === "resolved"
                    ? "success"
                    : alert.severity === "critical"
                      ? "danger"
                      : "warning"
                }
              >
                {alert.status === "resolved" ? "Resolved" : "Firing"}
              </Badge>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
