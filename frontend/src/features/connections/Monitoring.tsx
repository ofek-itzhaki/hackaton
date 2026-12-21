import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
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
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import type { Schema } from "@/lib/api";
import { useMonitoringActions } from "./mutations";
import { connectionQueries } from "./queries";

type Server = Schema["MonitoringServer"];
type Props = { site: string; server?: Server };

export function Monitoring() {
  const sites = useQuery(connectionQueries.sites());
  const servers = useQuery(connectionQueries.monitoring());
  if (sites.error || servers.error)
    return (
      <Card className="items-center gap-2 px-4">
        <p role="alert">Monitoring connections could not be loaded.</p>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            void sites.refetch();
            void servers.refetch();
          }}
        >
          Retry
        </Button>
      </Card>
    );
  if (!sites.data || !servers.data) return <Skeleton className="h-32 w-full" />;
  return (
    <section className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <h2 className="font-display text-lg font-semibold">Grafana LGTM</h2>
        <p className="text-base text-muted-foreground">
          Relay reads alert history from the Grafana of each datacenter, and
          simulator logs from its Loki data source. Add a Grafana MCP server to
          let Atlas also query logs, metrics and traces during an
          investigation.
        </p>
        <p className="text-sm text-muted-foreground">
          {servers.data.length} of {sites.data.length} configured
        </p>
      </header>
      <Card className="gap-0 py-0">
        <ul className="divide-y divide-border">
          {sites.data.map(({ id, location }) => (
            <MonitoringRow
              key={id}
              site={id}
              location={location}
              server={servers.data?.find((s) => s.datacenter_id === id)}
            />
          ))}
        </ul>
      </Card>
    </section>
  );
}

function MonitoringRow({
  site,
  location,
  server,
}: Props & { location: string }) {
  const [editing, setEditing] = useState(false);
  const { check, remove } = useMonitoringActions();
  const busy = check.isPending || remove.isPending;
  return (
    <li className="flex flex-wrap items-center gap-3 px-4 py-4">
      <div className="flex min-w-0 flex-1 basis-52 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <Badge shape="tag" size="md" tone="outline">
            {site}
          </Badge>
          <Badge
            tone={
              check.error
                ? "danger"
                : check.data?.length
                  ? "success"
                  : "neutral"
            }
            dot
          >
            {!server
              ? "Not connected"
              : check.error
                ? "Check failed"
                : check.data?.length
                  ? "Connected"
                  : "Polling alerts"}
          </Badge>
        </div>
        <span className="text-xs text-muted-foreground">
          {location}
          {server?.token_set && " · token stored"}
        </span>
        {server && (
          <>
            <a
              href={server.url}
              target="_blank"
              rel="noreferrer"
              className="truncate text-sm underline underline-offset-2"
            >
              {server.url}
            </a>
            <span
              className="truncate font-mono text-xs text-muted-foreground"
              title={server.mcp_url ?? undefined}
            >
              {server.mcp_url ?? "No MCP server · Atlas does not query Grafana"}
              {server.loki_uid && " · Loki " + server.loki_uid}
            </span>
          </>
        )}
        {check.data && (
          <p role="status" className="text-sm">
            {check.data.length
              ? "Read tools available · " + check.data.join(", ")
              : "Server reachable. No supported read-only Grafana tools found."}
          </p>
        )}
        {(check.error || remove.error) && (
          <p role="alert" className="text-sm text-destructive">
            {(check.error || remove.error)?.message}
          </p>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-1">
        {server?.mcp_url && (
          <Button
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={() => check.mutate(site)}
          >
            {check.isPending ? "Checking…" : "Test connection"}
          </Button>
        )}
        <Button
          variant="secondary"
          size="sm"
          disabled={busy}
          onClick={() => setEditing(true)}
        >
          {server ? "Edit" : "Connect"}
        </Button>
        {server && (
          <Button
            size="sm"
            variant="ghost"
            disabled={busy}
            className="text-destructive"
            onClick={() => {
              if (
                confirm(
                  "Disconnect Grafana from " +
                    site +
                    "? Relay stops reading its alerts and Atlas loses access to its monitoring data.",
                )
              ) {
                check.reset();
                remove.mutate(site);
              }
            }}
          >
            Disconnect
          </Button>
        )}
      </div>
      <Dialog open={editing} onOpenChange={setEditing}>
        {editing && (
          <MonitoringForm
            site={site}
            server={server}
            done={() => {
              check.reset();
              remove.reset();
              setEditing(false);
            }}
          />
        )}
      </Dialog>
    </li>
  );
}

function MonitoringForm({ site, server, done }: Props & { done: () => void }) {
  const { save } = useMonitoringActions();
  const sources = [
    ["loki_uid", "Loki"],
    ["prometheus_uid", "Mimir / Prometheus"],
    ["tempo_uid", "Tempo"],
  ] as const;
  return (
    <DialogContent className="max-h-9/10 overflow-y-auto sm:max-w-lg">
      <form
        className="grid gap-4 rounded-none border-0 p-0 shadow-none"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const value = (name: string) => String(data.get(name) ?? "").trim();
          save.mutate(
            {
              site,
              body: {
                url: value("url"),
                mcp_url: value("mcp_url") || null,
                token: value("token") || null,
                loki_uid: value("loki_uid") || null,
                prometheus_uid: value("prometheus_uid") || null,
                tempo_uid: value("tempo_uid") || null,
              },
            },
            { onSuccess: done },
          );
        }}
      >
        <DialogHeader>
          <DialogTitle>
            {server ? "Edit" : "Connect"} Grafana · {site}
          </DialogTitle>
          <DialogDescription>
            Relay polls this Grafana for alert history from the backend. The
            MCP server is optional.
          </DialogDescription>
        </DialogHeader>
        <Field>
          <FieldLabel htmlFor="grafana-url">Grafana URL</FieldLabel>
          <Input
            id="grafana-url"
            type="url"
            name="url"
            required
            maxLength={2000}
            placeholder="https://grafana.example.com"
            defaultValue={server?.url}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="grafana-mcp">
            MCP server URL (optional)
          </FieldLabel>
          <Input
            id="grafana-mcp"
            type="url"
            name="mcp_url"
            maxLength={2000}
            placeholder="https://mcp.example.com/mcp"
            defaultValue={server?.mcp_url ?? ""}
          />
          <FieldDescription>
            The Streamable HTTP endpoint Atlas uses to query Grafana.
          </FieldDescription>
        </Field>
        <Field>
          <FieldLabel htmlFor="grafana-token">
            MCP bearer token {server?.token_set ? "" : "(optional)"}
          </FieldLabel>
          <Input
            id="grafana-token"
            name="token"
            type="password"
            required={server?.token_set}
            autoComplete="off"
            maxLength={4096}
          />
          <FieldDescription>
            {server?.token_set
              ? "Enter the token again to save changes."
              : "Leave blank if the MCP server handles authentication."}{" "}
            Tokens are encrypted on the server.
          </FieldDescription>
        </Field>
        <details className="text-sm">
          <summary className="cursor-pointer font-medium">
            Data source UIDs (optional)
          </summary>
          <p className="my-2 text-xs text-muted-foreground">
            The Loki UID also turns on simulator log polling. Leave blank to use
            the default data source for each signal.
          </p>
          <div className="grid gap-3">
            {sources.map(([field, label]) => (
              <Field key={field}>
                <FieldLabel htmlFor={field}>{label}</FieldLabel>
                <Input
                  id={field}
                  name={field}
                  pattern="[a-zA-Z0-9_\-]+"
                  maxLength={40}
                  defaultValue={server?.[field] ?? ""}
                />
              </Field>
            ))}
          </div>
        </details>
        {save.error && (
          <p role="alert" className="text-sm text-destructive">
            {save.error.message}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="secondary" onClick={done}>
            Cancel
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  );
}
