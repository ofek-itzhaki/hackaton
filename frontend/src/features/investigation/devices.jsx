import { useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ContextMenu } from "@/components/ui/context-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { HoverCard } from "@/components/ui/hover-card";
import { Kbd } from "@/components/ui/kbd";
import { Popover } from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { TextField } from "@/components/ui/text-field";
import { TreeView } from "@/components/ui/tree-view";

import { NOT_MEASURED, words } from "./measured";

export const vendors = ["Check Point", "Cisco Nexus", "NetApp"];
export const panels = {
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
  return (
    <HoverCard
      disabled={disabled}
      side={device.col === 2 ? "left" : "right"}
      width={224}
      offset={14}
      openDelay={340}
      className="device-preview"
      content={
        <>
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
        </>
      }
    >
      {children}
    </HoverCard>
  );
}
export function DeviceMenu({ children, devices, go, hold }) {
  return (
    <ContextMenu
      width={214}
      aria-label="Device options"
      onOpenChange={(open) => {
        if (open) hold();
      }}
      items={(target) => {
        const id = target.closest("[data-equipment]")?.dataset.equipment;
        const d = devices.find((node) => node.id === id);
        if (!d) return [];
        return [
          { label: "Ask about " + id, onSelect: () => go(d, "chat") },
          { label: "View device evidence", onSelect: () => go(d, "knowledge") },
          { label: "Compare samples", onSelect: () => go(d, "snapshot") },
          {
            label: "Add to shift handoff",
            divider: true,
            onSelect: () => go(d, "notes"),
          },
        ];
      }}
    >
      {children}
    </ContextMenu>
  );
}
export function MapOptions({ prefs, setPrefs }) {
  const [open, setOpen] = useState(false),
    anchor = useRef();
  return (
    <div className="map-options">
      <Button
        variant="secondary"
        size="sm"
        aria-label="Map settings"
        title="Map settings"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        ref={anchor}
        icon={
          <svg
            width="16"
            height="16"
            viewBox="0 0 20 20"
            stroke="currentColor"
            strokeWidth="1.7"
            fill="white"
          >
            <path d="M1 6h18M1 14h18" />
            <circle cx="6" cy="6" r="2.5" />
            <circle cx="14" cy="14" r="2.5" />
          </svg>
        }
      />
      <Popover
        width={246}
        anchor={anchor}
        title="Map settings"
        align="end"
        open={open}
        onClose={() => setOpen(false)}
      >
        <div className="settings-list">
          {Object.entries({
            previews: "Device previews",
            spares: "Standby links",
            labels: "Status labels",
          }).map(([key, label]) => (
            <Switch
              size="sm"
              key={key}
              placement="end"
              checked={prefs[key]}
              onChange={(e) => setPrefs({ ...prefs, [key]: e.target.checked })}
              label={label}
            />
          ))}
        </div>
        <Separator />
        <div className="key-hint">
          Find a device <Kbd keys={["mod", "K"]} />
        </div>
      </Popover>
    </div>
  );
}
export function Explorer({ devices, selected, onPick }) {
  const [query, setQuery] = useState("");
  const term = query.trim().toLowerCase();
  const items = vendors
    .map((name, col) => ({
      id: name,
      label: name,
      children: devices
        .filter(
          (d) =>
            d.col === col &&
            [name, d.id, d.status, ...facts(d).flat()]
              .join(" ")
              .toLowerCase()
              .includes(term),
        )
        .map((d) => ({ id: d.id, label: d.id, meta: state(d) })),
    }))
    .filter((g) => g.children.length);
  return (
    <div className="explorer">
      <TextField
        label="Search this site"
        placeholder="Device, vendor, port or state"
        autoFocus
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        clearable
        onClear={() => setQuery("")}
      />
      {items.length ? (
        <TreeView
          key={term}
          aria-label="Device inventory"
          items={items}
          selected={selected?.id}
          defaultExpanded={vendors}
          onSelect={(id) => {
            const d = devices.find((n) => n.id === id);
            if (d) onPick(d);
          }}
        />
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
