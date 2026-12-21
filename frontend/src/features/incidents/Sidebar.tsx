import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import type { Schema } from "@/lib/api";
import { links } from "@/lib/route";
import { ago } from "@/lib/time";
import { newChatId, type Chat } from "../investigation/thread";
import { callKey, type Call } from "./calls";
import { useSimulateCall } from "./mutations";
import { incidentQueries } from "./queries";
import { readStatus, statusLabels, type Status } from "./status";

const glyphs: Partial<Record<Status, string>> = {
  failed: "M9 7v10M15 7v10",
  checked: "M6 12.5l4 4 8-9",
  resolved: "M6 12.5l4 4 8-9",
  waiting: "M12 6v7M12 17v.5",
  calling: "M12 6v7M12 17v.5",
};

function Brand() {
  return (
    <a className="brand" href={links.home} aria-label="Relay home">
      <svg
        width="26"
        height="24"
        viewBox="0 0 28 26"
        fill="none"
        stroke="currentColor"
        strokeWidth="4"
        aria-hidden="true"
      >
        <path d="M1 19 10 4h6L7 19m6 3L23 5m-2 17 5-9" />
      </svg>
      Relay
    </a>
  );
}

/** Every incident is a chat with Atlas. New calls slide in at the top. */
export function Sidebar({
  incidents,
  error,
  calls,
  openId,
  library,
  devices,
  chats,
  chatId,
  open,
  onClose,
}: {
  incidents?: Schema["Incident"][];
  error?: string;
  calls: Call[];
  openId?: string;
  library: boolean;
  devices: boolean;
  /** Questions about the infrastructure, outside any incident. */
  chats: Chat[];
  chatId?: string;
  /** On narrow screens the list is a drawer. */
  open: boolean;
  onClose: () => void;
}) {
  const simulate = useSimulateCall();
  // Outside the demo the server reads alerts from Grafana and refuses a simulated one.
  const demo = useQuery(incidentQueries.health()).data?.demo === true;
  // The incident that has been quiet the longest calls next.
  const next = incidents?.findLast((i) => i.latest_run?.status !== "running");
  const active = incidents?.filter((i) => i.status === "open") ?? [];
  const resolved = incidents?.filter((i) => i.status === "resolved") ?? [];
  // Resolved incidents stay folded, unless the one on screen is among them.
  const [showResolved, setShowResolved] = useState<boolean>();
  const resolvedOpen = showResolved ?? resolved.some((i) => i.id === openId);
  const rows = (list: Schema["Incident"][]) => (
    <ul>
      {list.map((incident) => {
        const key = callKey(incident);
        return (
          // Reopening an incident is a new row, so it enters again.
          <Row
            key={key}
            incident={incident}
            call={calls.find((c) => c.key === key)}
            current={incident.id === openId}
          />
        );
      })}
    </ul>
  );
  return (
    <>
      <nav
        id="incident-list"
        className="sidebar"
        aria-label="Incidents"
        data-open={open || undefined}
        onClick={(e) => {
          if ((e.target as Element).closest("a")) onClose();
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") onClose();
        }}
      >
        <header>
          <Brand />
          <Button
            variant="secondary"
            onClick={() => {
              onClose();
              // An unused chat is already a new one.
              if (chatId && !chats.some((c) => c.id === chatId))
                document.querySelector<HTMLElement>(".infra textarea")?.focus();
              else location.hash = links.chat(newChatId());
            }}
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            >
              <path d="M12 5v14M5 12h14" />
            </svg>
            New chat
          </Button>
        </header>
        <div className="side-scroll">
          {(error ?? simulate.error?.message) && (
            <p role="alert">{error ?? simulate.error?.message}</p>
          )}
          {active.length > 0 && (
            <section data-group="Incidents">
              <h2>
                Incidents
                <span className="side-count">{active.length} open</span>
              </h2>
              {rows(active)}
            </section>
          )}
          {resolved.length > 0 && (
            <Collapsible
              asChild
              open={resolvedOpen}
              onOpenChange={setShowResolved}
            >
              <section data-group="Resolved">
                <h2>
                  <CollapsibleTrigger asChild>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="group -mx-1.5 w-full justify-start px-1.5 text-xs font-medium text-muted-foreground"
                    >
                      <ChevronRightIcon className="transition-transform group-data-[state=open]:rotate-90" />
                      Resolved
                      <span className="ml-auto tabular-nums">
                        {resolved.length}
                      </span>
                    </Button>
                  </CollapsibleTrigger>
                </h2>
                <CollapsibleContent>{rows(resolved)}</CollapsibleContent>
              </section>
            </Collapsible>
          )}
          {chats.length > 0 && (
            <section data-group="Questions">
              <h2>Questions</h2>
              <ul>
                {chats.map(({ id, title, busy }) => (
                  <li key={id}>
                    <a
                      className="question-row"
                      href={links.chat(id)}
                      aria-current={id === chatId ? "page" : undefined}
                      title={title}
                    >
                      <span dir="auto">{title}</span>
                      {busy && <small>Thinking</small>}
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
        <footer>
          <Button
            asChild
            variant="ghost"
            size="sm"
            className="h-9 px-2.5 text-foreground aria-[current]:bg-border"
          >
            <a href={links.library} aria-current={library ? "page" : undefined}>
              <svg
                aria-hidden="true"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M5 4v16M10 4v16M14.5 4.8l4.5 15" />
              </svg>
              Library
            </a>
          </Button>
          <Button
            asChild
            variant="ghost"
            size="sm"
            className="h-9 px-2.5 text-foreground aria-[current]:bg-border"
          >
            <a href={links.devices} aria-current={devices ? "page" : undefined}>
              <svg
                aria-hidden="true"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M4 5h16v5H4zM4 14h16v5H4zM8 7.5h.01M8 16.5h.01" />
              </svg>
              Devices
            </a>
          </Button>
          {demo && (
            <Button
              variant="ghost"
              size="sm"
              className="h-9 px-2.5 text-foreground"
              title="Send a simulated alert"
              disabled={!next || simulate.isPending || calls.length > 0}
              onClick={() => {
                onClose();
                if (next) simulate.mutate(next.id);
              }}
            >
              Simulate call
            </Button>
          )}
        </footer>
      </nav>
      {open && (
        <div className="side-shade" aria-hidden="true" onClick={onClose} />
      )}
    </>
  );
}

function Row({
  incident,
  call,
  current,
}: {
  incident: Schema["Incident"];
  call?: Call;
  current: boolean;
}) {
  const status = readStatus(incident, call);
  const label =
    call?.stage === "away" ? "Atlas is on it" : statusLabels[status];
  return (
    <li className="chat-row" data-call={call?.stage}>
      <a
        href={links.incident(incident.id)}
        data-incident-row={incident.id}
        data-status={status}
        data-severity={incident.severity}
        aria-current={current ? "page" : undefined}
        title={incident.id + " · " + incident.title}
      >
        <i className="chat-mark" aria-hidden="true">
          {glyphs[status] && (
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d={glyphs[status]} />
            </svg>
          )}
        </i>
        <span className="chat-text">
          <b>{incident.title}</b>
          {incident.component && (
            <span className="block truncate text-xs text-muted-foreground">
              {[
                incident.component,
                incident.service,
                incident.path === "shared"
                  ? "Shared path"
                  : incident.path && "Path " + incident.path.toUpperCase(),
                (incident.alert_count ?? 0) > 1 &&
                  incident.alert_count + " alerts",
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
          )}
          <small>
            <span className="chat-status">{label}</span>
            <span>{incident.datacenter_id}</span>
            <time dateTime={incident.opened_at}>{ago(incident.opened_at)}</time>
          </small>
        </span>
      </a>
    </li>
  );
}
