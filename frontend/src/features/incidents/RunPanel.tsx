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
  useRunStream(run, events.isSuccess && !events.isFetching);
  const error = runs.error || start.error || events.error;
  return (
    <div className="extension">
      <p>
        Start a read-only mock investigation on the API. Its event log runs
        independently of the map replay.
      </p>
      <button
        className="primary"
        disabled={start.isPending || runs.isPending}
        onClick={() => start.mutate(id, { onSuccess: () => select("") })}
      >
        Run checks
      </button>
      {error && <p role="alert">{error.message}</p>}
      {runs.data?.length === 0 && <p>No runs yet.</p>}
      {run && (
        <>
          <label className="field">
            Investigation
            <select value={selected} onChange={(e) => select(e.target.value)}>
              <option value="">Latest run</option>
              {runs.data?.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.created_at.slice(0, 19)} UTC · {r.id.slice(0, 5)}
                </option>
              ))}
            </select>
          </label>
          <b role="status">{run.status}</b>
          <ol aria-live="polite">
            {events.data?.map((e) => (
              <li key={e.seq}>{e.label}</li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}
