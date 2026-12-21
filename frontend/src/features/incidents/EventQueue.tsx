import type { Schema } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Pressable } from "@/components/ui/button";
import { ago } from "@/lib/time";

type Delivery = Schema["StoredAlert"];
const SHOWN = 3;

/** The newest events of the incident, over the map. Choosing one opens all events. */
export function EventQueue({
  rows,
  onOpen,
}: {
  rows: Delivery[] | undefined;
  onOpen: () => void;
}) {
  if (!rows?.length) return null;
  const newest = rows.slice(-SHOWN).reverse();
  return (
    <section
      aria-label="Event queue"
      data-event-queue=""
      className="absolute top-16 left-5 z-10 grid w-60 gap-1.5 max-sm:hidden"
    >
      <p className="text-2xs font-medium text-muted-foreground">Event queue</p>
      <ol aria-live="polite" className="grid gap-1.5">
        {newest.map((alert) => (
          <li
            key={alert.id}
            // A narrow map keeps its whole width, so only the newest event fits beside it.
            className="animate-in fade-in slide-in-from-top-2 duration-300 ease-out motion-reduce:animate-none @max-5xl/map:not-first:hidden"
          >
            <Pressable
              onClick={onOpen}
              title="Show all events"
              className="grid w-full gap-1 rounded-md border border-border bg-background px-3 py-2 text-left shadow-float transition-colors hover:bg-subtle focus-visible:outline-2 focus-visible:outline-ring"
            >
              <span className="flex min-w-0 items-center gap-2 text-sm">
                <strong className="truncate">
                  {alert.labels.alertname || "Alert"}
                </strong>
                <span className="flex-1" />
                <Badge
                  dot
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
              </span>
              <span className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
                {alert.component && (
                  <Badge shape="tag" tone="outline">
                    {alert.component}
                  </Badge>
                )}
                <time
                  dateTime={alert.received_at}
                  title={new Date(alert.received_at).toLocaleString()}
                >
                  {ago(alert.received_at)}
                </time>
              </span>
            </Pressable>
          </li>
        ))}
      </ol>
    </section>
  );
}
