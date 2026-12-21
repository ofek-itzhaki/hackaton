import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { cn } from "cn";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { LabTopology } from "./LabTopology";
import { Monitoring } from "./Monitoring";
import type { Schema } from "@/lib/api";
import { useConnectionActions } from "./mutations";
import { connectionQueries } from "./queries";

type Component = Schema["Component"];
type Kind = Component["kind"];

const kinds: Record<Kind, string> = {
  checkpoint_firewall: "Check Point firewall",
  checkpoint_management: "Check Point management",
  dell_server: "Dell server",
  cisco_server: "Cisco server",
  linux_server: "Linux server",
  netapp_storage: "NetApp storage",
  cisco_switch: "Cisco switch",
};

/** The components discovery found, and the MCP server Atlas reads each one through. */
export function DevicesPage() {
  const [tab, setTab] = useState("components");
  return (
    <div className="h-(--page) overflow-y-auto bg-canvas">
      {/* The drawing needs the width of four columns. */}
      <div
        className={cn(
          "mx-auto flex flex-col gap-5 px-5 py-8 sm:px-10 sm:py-12",
          tab === "topology" ? "max-w-6xl" : "max-w-4xl",
        )}
      >
        <h1 className="font-display text-xl font-semibold">Devices</h1>
        <Tabs value={tab} onValueChange={setTab} className="gap-6">
          <TabsList variant="line" aria-label="Connections">
            <TabsTrigger value="components">Components</TabsTrigger>
            <TabsTrigger value="monitoring">Monitoring</TabsTrigger>
            <TabsTrigger value="topology">Topology</TabsTrigger>
          </TabsList>
          <TabsContent value="components">
            <Components />
          </TabsContent>
          <TabsContent value="monitoring">
            <Monitoring />
          </TabsContent>
          <TabsContent value="topology">
            <LabTopology />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}

function Components() {
  const list = useQuery(connectionQueries.components());
  const { disconnect } = useConnectionActions();
  // The component whose connection is being edited.
  const [editing, setEditing] = useState<Component | null>(null);
  const connected = list.data?.filter((c) => c.connection).length ?? 0;
  const lab = list.data?.some((c) => c.found_by === "lab");
  return (
    <>
      <div className="flex flex-col gap-6">
        <header className="flex flex-col gap-2">
          <p className="text-base text-muted-foreground">
            Components that discovery found. Connect one to its vendor&apos;s
            MCP server, and Atlas can read it during an investigation. Atlas
            only reads.
          </p>
          {list.data && (
            <p className="text-sm text-muted-foreground">
              {connected} of {list.data.length} connected
              {lab &&
                " · Discovery is not connected yet. This is the lab list."}
            </p>
          )}
        </header>
        {disconnect.error && <p role="alert">{disconnect.error.message}</p>}
        {list.error ? (
          <Card className="items-center gap-2 px-4 text-center">
            <p role="alert" className="text-muted-foreground">
              The devices did not load.
            </p>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void list.refetch()}
            >
              Retry
            </Button>
          </Card>
        ) : !list.data ? (
          <Card className="gap-0 py-0">
            {[0, 1, 2].map((i) => (
              <div key={i} className="flex items-center gap-3 px-4 py-3">
                <Skeleton className="h-10 w-full" />
              </div>
            ))}
          </Card>
        ) : list.data.length === 0 ? (
          <EmptyState
            title="No devices found"
            text="Components appear here once discovery finds them."
          />
        ) : (
          <Card className="gap-0 py-0">
            <ul className="divide-y divide-border">
              {list.data.map((component) => (
                <Row
                  key={component.id}
                  component={component}
                  busy={disconnect.isPending}
                  onEdit={() => setEditing(component)}
                  onDisconnect={() => {
                    if (
                      confirm(
                        "Disconnect " +
                          component.id +
                          "? Atlas will no longer read it.",
                      )
                    )
                      disconnect.mutate(component.id);
                  }}
                />
              ))}
            </ul>
          </Card>
        )}
      </div>
      <Dialog
        open={Boolean(editing)}
        onOpenChange={(next) => {
          if (!next) setEditing(null);
        }}
      >
        {editing && (
          <ConnectForm
            key={editing.id}
            component={editing}
            onDone={() => setEditing(null)}
          />
        )}
      </Dialog>
    </>
  );
}

function Row({
  component,
  busy,
  onEdit,
  onDisconnect,
}: {
  component: Component;
  busy: boolean;
  onEdit: () => void;
  onDisconnect: () => void;
}) {
  const { connection } = component;
  const detail = [
    kinds[component.kind],
    component.datacenter_id,
    "found by " + component.found_by,
  ];
  return (
    <li className="flex flex-wrap items-center gap-3 px-4 py-3">
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="flex items-center gap-2">
          <Badge shape="tag" size="md" tone="outline">
            {component.id}
          </Badge>
          <Badge tone={connection ? "success" : "neutral"} dot>
            {connection ? "Connected" : "Not connected"}
          </Badge>
        </span>
        <span className="truncate text-xs text-muted-foreground">
          {detail.join(" · ")}
        </span>
        {connection && (
          <span
            className="truncate font-mono text-xs text-muted-foreground"
            title={connection.url}
          >
            {connection.kind !== component.kind &&
              kinds[connection.kind] + " · "}
            {connection.url}
            {connection.token_set ? " · token stored" : " · no token"}
          </span>
        )}
      </span>
      <span className="flex items-center gap-1">
        <Button variant="secondary" size="sm" onClick={onEdit}>
          {connection ? "Edit" : "Connect"}
        </Button>
        {connection && (
          <Button
            variant="ghost"
            size="icon-sm"
            className="hover:bg-destructive-soft hover:text-destructive"
            disabled={busy}
            aria-label={"Disconnect " + component.id}
            title={"Disconnect " + component.id}
            onClick={onDisconnect}
          >
            <svg
              aria-hidden="true"
              width="15"
              height="15"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
            </svg>
          </Button>
        )}
      </span>
    </li>
  );
}

/** Kind, URL and token of one component's MCP server. The stored token is never shown. */
function ConnectForm({
  component,
  onDone,
}: {
  component: Component;
  onDone: () => void;
}) {
  const { connect } = useConnectionActions();
  const [kind, setKind] = useState<Kind>(
    component.connection?.kind ?? component.kind,
  );
  const [url, setUrl] = useState(component.connection?.url ?? "");
  const [token, setToken] = useState("");
  const id = "connect-" + component.id;
  return (
    <DialogContent className="sm:max-w-md">
      {/* The legacy stylesheet draws a frame around every form. */}
      <form
        className="grid gap-4 rounded-none border-0 p-0 shadow-none"
        onSubmit={(e) => {
          e.preventDefault();
          connect.mutate(
            {
              component_id: component.id,
              // An empty field means the server needs no token.
              body: token ? { kind, url, token } : { kind, url },
            },
            { onSuccess: onDone },
          );
        }}
      >
        <DialogHeader>
          <DialogTitle>Connect {component.id}</DialogTitle>
          <DialogDescription>
            Atlas reads this component through its vendor&apos;s MCP server,
            with a fixed token or none.
          </DialogDescription>
        </DialogHeader>
        <Field>
          <FieldLabel htmlFor={id + "-kind"}>Vendor</FieldLabel>
          <NativeSelect
            id={id + "-kind"}
            className="w-full"
            value={kind}
            onChange={(e) => setKind(e.target.value as Kind)}
          >
            {Object.entries(kinds).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field>
          <FieldLabel htmlFor={id + "-url"}>MCP server URL</FieldLabel>
          <Input
            id={id + "-url"}
            type="url"
            required
            maxLength={2000}
            placeholder="https://mcp.example.lab/mcp"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor={id + "-token"}>Token</FieldLabel>
          <Input
            id={id + "-token"}
            type="password"
            autoComplete="off"
            maxLength={4096}
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
          <FieldDescription>
            Leave it empty if the server needs no token. A token is sent as a
            bearer token, stored on the server and never shown again
            {component.connection?.token_set &&
              ", so enter it again to keep it when you save a change"}
            .
          </FieldDescription>
        </Field>
        {connect.error && (
          <p role="alert" className="text-sm text-destructive">
            {connect.error.message}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="secondary" onClick={onDone}>
            Cancel
          </Button>
          <Button type="submit" disabled={connect.isPending}>
            {connect.isPending ? "Saving…" : "Save"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  );
}
