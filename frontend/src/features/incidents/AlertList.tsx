import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { incidentQueries } from "./queries";

export function AlertList({ id }: { id: string }) {
  const alerts = useQuery(incidentQueries.alerts(id));
  if (alerts.error) return <p role="alert">{alerts.error.message}</p>;
  if (!alerts.data) return <p>Loading alerts…</p>;
  if (!alerts.data.length) return <p>No alerts attached.</p>;
  return (
    <ol aria-label="Incident alerts" className="divide-y divide-border">
      {alerts.data.map(({ fingerprint, startsAt, labels, status }) => (
        <li
          key={JSON.stringify([fingerprint, startsAt])}
          className="flex items-center justify-between gap-3 py-3"
        >
          <div className="min-w-0 text-sm wrap-anywhere">
            <strong>{labels.alertname || "Alert"}</strong>
            <p>
              {[labels.component, labels.svc, labels.port]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <time className="text-xs text-muted-foreground" dateTime={startsAt}>
              {new Date(startsAt).toLocaleString()}
            </time>
          </div>
          <Badge
            tone={
              status === "resolved"
                ? "success"
                : labels.severity === "critical"
                  ? "danger"
                  : "warning"
            }
          >
            {status === "resolved" ? "Resolved" : "Firing"}
          </Badge>
        </li>
      ))}
    </ol>
  );
}
