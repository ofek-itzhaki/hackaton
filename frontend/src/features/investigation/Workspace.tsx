import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { incidentQueries } from "../incidents/queries";
import { integrationQueries } from "../integrations/queries";
import { topologyQueries } from "../topology/queries";
import Tour from "./tour";
import type { Schema } from "@/lib/api";

export default function Workspace() {
  const [selected, select] = useState("");
  const list = useQuery(incidentQueries.list());
  const incident = list.data?.find((d) => d.id === selected) ?? list.data?.[0];
  if (!incident)
    return (
      <p className="loading">
        {list.isPending
          ? "Opening Relay…"
          : list.isError
            ? "Cannot reach Relay API. Start the backend with make dev."
            : "No incidents."}{" "}
        <button onClick={() => list.refetch()}>Retry</button>
      </p>
    );
  return (
    <Review
      key={incident.id}
      incident={incident}
      list={list.data ?? []}
      select={select}
    />
  );
}
function Review({
  incident,
  list,
  select,
}: {
  incident: Schema["Incident"];
  list: Schema["Incident"][];
  select: (id: string) => void;
}) {
  const report = useQuery(incidentQueries.report(incident.id));
  const snapshot = useQuery(integrationQueries.snapshot(incident.id));
  const topology = useQuery(topologyQueries.map(incident.id));
  const error = report.error || snapshot.error || topology.error;
  if (!report.data || !snapshot.data || !topology.data)
    return (
      <div className="loading">
        {error ? (
          <>
            <p role="alert">{error.message}</p>
            <button
              onClick={() => {
                void report.refetch();
                void snapshot.refetch();
                void topology.refetch();
              }}
            >
              Retry
            </button>
          </>
        ) : (
          "Loading evidence…"
        )}
      </div>
    );
  return (
    <Tour
      incident={incident}
      list={list}
      change={select}
      report={report.data}
      telemetry={snapshot.data}
      topology={topology.data}
    />
  );
}
