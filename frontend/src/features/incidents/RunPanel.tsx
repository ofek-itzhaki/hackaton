import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useQuery } from "@tanstack/react-query";
import { incidentQueries } from "./queries";
import { useStartRun } from "./mutations";
import { useRunStream } from "./stream";
import { useState } from "react";

export function RunPanel({ id }: { id: string }) {
  const runs = useQuery(incidentQueries.runs(id));
  const start = useStartRun();
  const [selected, select] = useState("");
  const run = runs.data?.find((r) => r.id === selected) ?? runs.data?.[0];
  const events = useQuery(incidentQueries.events(run?.id ?? ""));
  // The chat already streams the latest run. Never open a second stream for it.
  const other = run?.id === runs.data?.[0]?.id ? undefined : run;
  useRunStream(other, events.isSuccess && !events.isFetching);
  const error = runs.error || start.error || events.error;
  return (
    <div className="extension">
      <Button
        loading={start.isPending}
        disabled={runs.isPending}
        onClick={() => start.mutate(id, { onSuccess: () => select("") })}
      >
        Run checks
      </Button>
      {error && <p role="alert">{error.message}</p>}
      {runs.data?.length === 0 && <p>No runs yet.</p>}
      {run && (
        <>
          <div className="field">
            <select
              aria-label="Investigation"
              value={selected}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">Latest run</option>
              {runs.data?.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.created_at.slice(5, 16).replace("T", " ")} UTC
                </option>
              ))}
            </select>
          </div>
          <div role="status">
            <Badge
              size="md"
              live={run.status === "running"}
              tone={
                run.status === "running"
                  ? "purple"
                  : run.status === "completed"
                    ? "success"
                    : "warning"
              }
            >
              {run.status === "running"
                ? "Running"
                : run.status === "completed"
                  ? "Completed"
                  : "Stopped"}
            </Badge>
          </div>
          <ol aria-live="polite">
            {events.data
              ?.filter(
                (e) => !["agent.thinking", "tool.started"].includes(e.type),
              )
              .map((e) => (
                <li key={e.seq}>{e.label}</li>
              ))}
          </ol>
        </>
      )}
    </div>
  );
}
