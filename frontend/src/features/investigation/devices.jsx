import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, Pressable } from "@/components/ui/button";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuSeparator,
  ContextMenuTrigger,
} from "@/components/ui/context-menu";
import { EmptyState } from "@/components/ui/empty";
import { Field, FieldLabel } from "@/components/ui/field";
import {
  HoverCard,
  HoverCardContent,
  HoverCardTrigger,
} from "@/components/ui/hover-card";
import { Input } from "@/components/ui/input";
import { Kbd, KbdGroup } from "@/components/ui/kbd";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";

import { NOT_MEASURED, words } from "./measured";

export const vendors = ["Check Point", "Cisco Nexus", "NetApp"];
export const panels = {
  alerts: "Alerts",
  events: "Events",
  knowledge: "Used by Atlas",
  sources: "Sources & servers",
  report: "Report",
  snapshot: "Compare samples",
  devices: "Device explorer",
  notes: "Shift handoff",
};

const count = (errors) => (errors == null ? NOT_MEASURED : String(errors));
function facts(device) {
  const { i, col } = device;
  if (col === 0)
    return [
      ["Cluster", "CP-HA"],
      ["Peer", i === 0 ? "CP-02" : "CP-01"],
      ["Sync", words(device.sync)],
    ];
  const link = device.facts;
  return [
    ["Port", link.port ?? link.current_port ?? "Unknown"],
    [
      "Peer",
      link.neighbor ? [link.neighbor, link.remote_port].join(" · ") : "Unknown",
    ],
    col === 1
      ? ["CRC in 30 s", count(device.crc)]
      : ["Interface", link.lif ?? "Unknown"],
  ];
}
function state(device) {
  return (
    <Badge
      dot
      tone={
        device.bad
          ? "danger"
          : device.status === "Standby" || !device.known
            ? "neutral"
            : "success"
      }
    >
      {device.status}
    </Badge>
  );
}
export function DevicePreview({ children, device, disabled }) {
  if (disabled) return children;
  return (
    <HoverCard openDelay={340} closeDelay={80}>
      <HoverCardTrigger asChild>{children}</HoverCardTrigger>
      <HoverCardContent
        side={device.col === 2 ? "left" : "right"}
        sideOffset={14}
        className="device-preview w-56"
      >
        <div className="brief-row">
          <b>{device.id}</b>
          {state(device)}
        </div>
        <div className="subtle">{vendors[device.col]}</div>
        <Separator />
        {facts(device).map(([name, value]) => (
          <div className="brief-row" key={name}>
            <span>{name}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </HoverCardContent>
    </HoverCard>
  );
}
export function DeviceMenu({ children, devices, go, hold }) {
  const [device, setDevice] = useState(null);
  return (
    <ContextMenu
      onOpenChange={(open) => {
        if (open) hold();
      }}
    >
      <ContextMenuTrigger
        asChild
        // The menu is about one device. Elsewhere on the map the browser's own menu opens.
        onContextMenuCapture={(e) => {
          const id = e.target.closest("[data-equipment]")?.dataset.equipment;
          const found = devices.find((node) => node.id === id);
          if (found) setDevice(found);
          else e.stopPropagation();
        }}
      >
        {children}
      </ContextMenuTrigger>
      {device && (
        <ContextMenuContent className="w-56" aria-label="Device options">
          <ContextMenuItem onSelect={() => go(device, "chat")}>
            Ask about {device.id}
          </ContextMenuItem>
          <ContextMenuItem onSelect={() => go(device, "knowledge")}>
            View device evidence
          </ContextMenuItem>
          <ContextMenuItem onSelect={() => go(device, "snapshot")}>
            Compare samples
          </ContextMenuItem>
          <ContextMenuSeparator />
          <ContextMenuItem onSelect={() => go(device, "notes")}>
            Add to shift handoff
          </ContextMenuItem>
        </ContextMenuContent>
      )}
    </ContextMenu>
  );
}
export function MapOptions({ prefs, setPrefs }) {
  return (
    <div className="map-options">
      <Popover>
        <PopoverTrigger asChild>
          <Button
            variant="secondary"
            size="icon-sm"
            aria-label="Map settings"
            title="Map settings"
          >
            <svg
              viewBox="0 0 20 20"
              stroke="currentColor"
              strokeWidth="1.7"
              fill="white"
              aria-hidden="true"
            >
              <path d="M1 6h18M1 14h18" />
              <circle cx="6" cy="6" r="2.5" />
              <circle cx="14" cy="14" r="2.5" />
            </svg>
          </Button>
        </PopoverTrigger>
        <PopoverContent align="end" className="w-60" aria-label="Map settings">
          <b className="text-sm font-semibold">Map settings</b>
          {Object.entries({
            previews: "Device previews",
            spares: "Standby links",
            labels: "Status labels",
          }).map(([key, label]) => (
            <label
              key={key}
              className="flex items-center justify-between gap-3 text-sm"
            >
              {label}
              <Switch
                checked={prefs[key]}
                onCheckedChange={(on) => setPrefs({ ...prefs, [key]: on })}
              />
            </label>
          ))}
          <Separator />
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            Find a device
            <KbdGroup>
              <Kbd>⌘</Kbd>
              <Kbd>K</Kbd>
            </KbdGroup>
          </div>
        </PopoverContent>
      </Popover>
    </div>
  );
}
export function Explorer({ devices, selected, onPick }) {
  const [query, setQuery] = useState("");
  const term = query.trim().toLowerCase();
  const groups = vendors
    .map((name, col) => ({
      name,
      devices: devices.filter(
        (d) =>
          d.col === col &&
          [name, d.id, d.status, ...facts(d).flat()]
            .join(" ")
            .toLowerCase()
            .includes(term),
      ),
    }))
    .filter((g) => g.devices.length);
  return (
    <div className="explorer">
      <Field>
        <FieldLabel htmlFor="device-search">Search this site</FieldLabel>
        <Input
          id="device-search"
          type="search"
          placeholder="Device, vendor, port or state"
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </Field>
      {groups.length ? (
        <div className="grid gap-4" aria-label="Device inventory">
          {groups.map((group) => (
            <section key={group.name} className="grid gap-1">
              <h3 className="px-2 text-xs font-medium text-muted-foreground">
                {group.name}
              </h3>
              {group.devices.map((d) => (
                <Pressable
                  key={d.id}
                  aria-current={selected?.id === d.id || undefined}
                  className="flex h-10 items-center justify-between gap-2 rounded-sm px-2 text-base font-medium hover:bg-subtle aria-[current]:bg-subtle"
                  onClick={() => onPick(d)}
                >
                  {d.id}
                  {state(d)}
                </Pressable>
              ))}
            </section>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No matching devices"
          text="Try a vendor name or a shorter device ID."
          bare
          action={
            <Button size="sm" variant="secondary" onClick={() => setQuery("")}>
              Clear search
            </Button>
          }
        />
      )}
    </div>
  );
}
