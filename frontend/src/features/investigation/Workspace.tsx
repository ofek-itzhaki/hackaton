import { useQuery } from "@tanstack/react-query";
import { links, useRoute } from "@/lib/route";
import type { Schema } from "@/lib/api";
import { AppBar } from "../datacenters/AppBar";
import { DatacenterPage } from "../datacenters/DatacenterPage";
import { HomePage } from "../datacenters/HomePage";
import { useInvestigation } from "../incidents/live";
import { incidentQueries } from "../incidents/queries";
import { integrationQueries } from "../integrations/queries";
import { KnowledgePanel } from "../knowledge/KnowledgePanel";
import { topologyQueries } from "../topology/queries";
import Tour from "./tour";

export default function Workspace() {
  const route = useRoute();
  switch (route.page) {
    case "library":
      return (
        <>
          <AppBar />
          <KnowledgePanel
            back="Datacenters"
            onBack={() => (location.hash = links.home)}
          />
        </>
      );
    case "datacenter":
      return <DatacenterPage key={route.id} id={route.id} />;
    case "incident":
      // The key drops every answer that belongs to another incident.
      return <Review key={route.id} id={route.id} library={route.library} />;
    default:
      return <HomePage />;
  }
}
function Review({ id, library }: { id: string; library: boolean }) {
  const incident = useQuery(incidentQueries.detail(id));
  const report = useQuery(incidentQueries.report(id));
  const snapshot = useQuery(integrationQueries.snapshot(id));
  const topology = useQuery(topologyQueries.map(id));
  const investigation = useInvestigation(id);
  const queries = [incident, report, snapshot, topology];
  const error = queries.find((q) => q.error)?.error ?? investigation.error;
  if (
    !incident.data ||
    !report.data ||
    !snapshot.data ||
    !topology.data ||
    !investigation.ready
  )
    return (
      <>
        <AppBar />
        <div className="loading">
          {error ? (
            <>
              <p role="alert">{error.message}</p>
              <button onClick={() => queries.forEach((q) => void q.refetch())}>
                Retry
              </button>
              <a href={links.home}>Datacenters</a>
            </>
          ) : (
            "Loading evidence…"
          )}
        </div>
      </>
    );
  return (
    <Tour
      incident={incident.data satisfies Schema["Incident"]}
      investigation={investigation}
      library={library}
      report={report.data}
      telemetry={snapshot.data}
      topology={topology.data}
    />
  );
}
