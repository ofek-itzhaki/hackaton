import { Button } from "@/components/ui/button";
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { EmptyState } from "@/components/ui/empty";
import { links, parseRoute, useRoute } from "@/lib/route";
import type { Schema } from "@/lib/api";
import { InfrastructureChat } from "../agent/InfrastructureChat";
import { DevicesPage } from "../connections/DevicesPage";
import { CallFlight } from "../incidents/CallFlight";
import { Sidebar } from "../incidents/Sidebar";
import { useCalls, type Call } from "../incidents/calls";
import { useInvestigation } from "../incidents/live";
import { incidentQueries } from "../incidents/queries";
import { integrationQueries } from "../integrations/queries";
import { HomePage } from "../home/HomePage";
import { KnowledgePanel } from "../knowledge/KnowledgePanel";
import { topologyQueries } from "../topology/queries";
import { nothing } from "./measured";
import { isEngaged, readThread, useChats } from "./thread";
import Tour from "./tour";

export default function Workspace() {
  const route = useRoute();
  const list = useQuery(incidentQueries.list());
  const [menu, setMenu] = useState(false);
  const client = useQueryClient();
  const chats = useChats();
  const openId = route.page === "incident" ? route.id : undefined;
  const incident = list.data?.find((i) => i.id === openId);
  const { call, queue, stage, finish } = useCalls(list.data, openId);
  const calling = list.data?.find((i) => i.id === call?.id);

  // Every chat is ready before it is opened, so switching never shows a blank.
  useEffect(() => {
    for (const { id, latest_run } of list.data ?? []) {
      const ignore = () => {};
      client.ensureQueryData(incidentQueries.report(id)).catch(ignore);
      client.ensureQueryData(integrationQueries.snapshot(id)).catch(ignore);
      client.ensureQueryData(topologyQueries.map(id)).catch(ignore);
      if (latest_run?.status === "completed")
        client
          .ensureQueryData(incidentQueries.events(latest_run.id))
          .catch(ignore);
    }
  }, [client, list.data]);

  // Atlas brings the reader along, unless they are in the middle of something.
  function read() {
    const here = parseRoute(location.hash);
    // Nor is a person who is connecting a device.
    if (!call || here.page === "library" || here.page === "devices") return;
    // A question about the infrastructure is not interrupted either.
    if (here.page === "chat") {
      const thread = readThread(here.id);
      if (thread.messages.length || isEngaged(thread)) return;
    }
    const id = here.page === "incident" ? here.id : undefined;
    const busy =
      id &&
      id !== call.id &&
      ((here.page === "incident" && here.library) ||
        isEngaged(readThread(id)) ||
        incident?.latest_run?.status === "running");
    if (busy) return id;
    if (id !== call.id) location.hash = links.incident(call.id);
    return call.id;
  }

  return (
    <div
      className="shell"
      data-dispatched={call?.stage === "away" ? "" : undefined}
    >
      <Sidebar
        incidents={list.data}
        error={list.error?.message}
        calls={queue}
        openId={openId}
        library={route.page === "library"}
        devices={route.page === "devices"}
        chats={chats}
        chatId={route.page === "chat" ? route.id : undefined}
        open={menu}
        onClose={() => setMenu(false)}
      />
      <div className="stage">
        <header className="topbar">
          <Button
            variant="ghost"
            size="icon"
            className="menu-button"
            aria-label="Show incidents"
            aria-expanded={menu}
            aria-controls="incident-list"
            onClick={() => setMenu(!menu)}
          >
            <svg
              aria-hidden="true"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            >
              <path d="M4 7h16M4 12h16M4 17h10" />
            </svg>
          </Button>
          <b>
            {route.page === "library"
              ? "Library"
              : route.page === "devices"
                ? "Devices"
                : route.page === "chat"
                  ? (chats.find((c) => c.id === route.id)?.title ?? "New chat")
                  : (incident?.title ?? "Relay")}
          </b>
        </header>
        {route.page === "home" ? (
          <HomePage incidents={list.data} />
        ) : route.page === "library" ? (
          <KnowledgePanel />
        ) : route.page === "devices" ? (
          <DevicesPage />
        ) : route.page === "chat" ? (
          <InfrastructureChat key={route.id} id={route.id} />
        ) : incident && route.page === "incident" ? (
          // The key drops every answer that belongs to another incident.
          <Review
            key={incident.id}
            incident={incident}
            library={route.library}
            call={call?.id === incident.id ? call : undefined}
            onGreeted={() => call && finish(call.key)}
          />
        ) : (
          <div className="loading">
            {list.error ? (
              <>
                <p role="alert">{list.error.message}</p>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void list.refetch()}
                >
                  Retry
                </Button>
              </>
            ) : !list.data ? (
              "Loading incidents…"
            ) : openId ? (
              <p>This incident does not exist.</p>
            ) : (
              list.data.length === 0 && <EmptyState title="No incidents" bare />
            )}
          </div>
        )}
      </div>
      {call && calling && (
        <CallFlight
          key={call.key}
          call={call}
          from={calling.datacenter_id}
          hasDock={() => {
            const here = parseRoute(location.hash);
            return here.page === "incident" && !here.library;
          }}
          onLeave={() => stage("away")}
          onRead={read}
          onBack={() => {
            const here = parseRoute(location.hash);
            if (here.page === "incident" && here.id === call.id)
              stage("greeting");
            else finish(call.key);
          }}
        />
      )}
    </div>
  );
}
function Review({
  incident,
  library,
  call,
  onGreeted,
}: {
  incident: Schema["Incident"];
  library: boolean;
  call?: Call;
  onGreeted: () => void;
}) {
  const { id } = incident;
  const report = useQuery(incidentQueries.report(id));
  const snapshot = useQuery(integrationQueries.snapshot(id));
  const topology = useQuery(topologyQueries.map(id));
  const investigation = useInvestigation(incident, !!call);
  // A part that fails is named below the map. The rest keeps working.
  const parts = [report, snapshot, topology];
  const failed = parts.filter((q) => q.error && !q.data);
  if (
    parts.some((q) => q.isPending && !q.error) ||
    (!investigation.ready && !investigation.error)
  )
    return <div className="loading">Loading evidence…</div>;
  return (
    <>
      <Tour
        incident={incident}
        investigation={investigation}
        callStage={call?.stage}
        onGreeted={onGreeted}
        library={library}
        report={report.data ?? nothing.report(id)}
        telemetry={snapshot.data ?? nothing.snapshot}
        topology={topology.data ?? nothing.topology}
      />
      {failed.length > 0 && (
        <div className="partial" role="alert">
          <span>Some of the evidence did not load.</span>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => failed.forEach((q) => void q.refetch())}
          >
            Retry
          </Button>
        </div>
      )}
    </>
  );
}
