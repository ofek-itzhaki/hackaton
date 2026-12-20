import { useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ChangeSummary } from "@/components/ui/change-summary";
import { CodeBlock } from "@/components/ui/code-block";
import { ContextMenu } from "@/components/ui/context-menu";
import { DropdownMenu } from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { HoverCard } from "@/components/ui/hover-card";
import { Kbd } from "@/components/ui/kbd";
import { NumberTicker } from "@/components/ui/number-ticker";
import { Popover } from "@/components/ui/popover";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { TagInput } from "@/components/ui/tag-input";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { TreeView } from "@/components/ui/tree-view";

const vendors = ["Check Point", "Cisco Nexus", "NetApp"];
export const panels = {
  knowledge: "Knowledge",
  sources: "Sources & servers",
  runs: "Investigations",
  checks: "Recorded checks",
  report: "Incident report",
  snapshot: "Compare samples",
  devices: "Device explorer",
  notes: "Shift handoff",
};

function facts(device, ha) {
  const { i, col } = device;
  if (col === 0)
    return [
      ["Cluster", "CP-HA"],
      ["Peer", i === 0 ? "CP-02" : "CP-01"],
      ["Sync", ha ? "Unavailable" : "In sync"],
    ];
  const link = device.facts;
  return [
    ["Port", link.port ?? link.current_port ?? "Unknown"],
    [
      "Peer",
      link.neighbor ? [link.neighbor, link.remote_port].join(" · ") : "Unknown",
    ],
    col === 1
      ? ["CRC in 30 s", device.crc == null ? "Baseline" : String(device.crc)]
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
          : device.status === "Standby"
            ? "neutral"
            : "success"
      }
    >
      {device.status}
    </Badge>
  );
}
export function DevicePreview({ children, device, ha, disabled }) {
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
          <div className="subtle">{vendors[device.col]} · DC-01</div>
          <Separator />
          {facts(device, ha).map(([name, value]) => (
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
          { label: "View device evidence", onSelect: () => go(d, "checks") },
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
export function Options({ inspect, hold }) {
  return (
    <DropdownMenu
      align="end"
      width={218}
      title="Investigation"
      onOpenChange={(open) => {
        if (open) hold();
      }}
      trigger={({ triggerProps }) => (
        <button
          className="ctrl"
          aria-label="Investigation menu"
          {...triggerProps}
        >
          <svg width="20" height="16" viewBox="0 0 20 16" fill="currentColor">
            {[4, 10, 16].map((x) => (
              <circle key={x} cx={x} cy="8" r="1.5" />
            ))}
          </svg>
        </button>
      )}
      items={[
        "devices",
        "snapshot",
        "checks",
        "knowledge",
        "sources",
        "runs",
        "notes",
        "report",
      ].map((id) => ({
        label: panels[id],
        divider: id === "notes",
        onSelect: () => inspect(id),
      }))}
    />
  );
}
export function MapOptions({ prefs, setPrefs }) {
  const [open, setOpen] = useState(false),
    anchor = useRef();
  return (
    <div className="map-options">
      <button
        className="ctrl"
        aria-label="Map settings"
        title="Map settings"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        ref={anchor}
      >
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
      </button>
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
            [name, d.id, d.status, ...facts(d, devices[1].bad).flat()]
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
          aria-label="DC-01 inventory"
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
const phases = [
  { value: "0", label: "Before", sample: 0, cluster: 0 },
  { value: "warn", label: "Warning", sample: 3 },
  { value: "1", label: "Incident", sample: 4, cluster: 1 },
  { value: "2", label: "Recovery", sample: 7, cluster: 3 },
];
export function sampleAt(ha, phase, telemetry, server) {
  const rows = telemetry.samples;
  const choosePhase = phases.filter(
    (item) => !ha || item.cluster !== undefined,
  );
  const n = choosePhase.find((item) => item.value === phase)[
    ha ? "cluster" : "sample"
  ];
  const s = rows[n],
    baseline = rows[0];
  const prev = rows[n - 1];
  const errors = ha ? 0 : prev ? s.sw01_crc - prev.sw01_crc : null;
  return {
    s,
    rows,
    server,
    prev,
    baseline,
    choosePhase,
    errors,
    down: s["CP-02"] === "down",
    phase,
    label: choosePhase.find((item) => item.value === phase).label,
  };
}
export function Samples({ ha, snapshot, change }) {
  const { s, prev, baseline, choosePhase, phase } = snapshot;
  const recovery = phase === "2";
  const before = phase === "0";
  const warning = phase === "warn";
  const increments = snapshot.rows
    .slice(1, 4)
    .map((row, i) => row.sw01_crc - snapshot.rows[i].sw01_crc);
  const changes = snapshot.server
    ? [
        { label: "CPU on SRV-01", change: s.cpu_pct + "%" },
        { label: "Local wait", change: s.local_wait_ms + " ms" },
        { label: "New CRCs", change: String(snapshot.errors ?? "Baseline") },
      ]
    : ha
      ? [
          { label: "CP-01", change: s["CP-01"] },
          {
            label: "CP-02",
            change: s["CP-02"],
            tone: before ? "neutral" : recovery ? "good" : "bad",
          },
          {
            label: "State sync",
            change: s.sync.replaceAll("_", " "),
            tone: before ? "neutral" : recovery ? "good" : "bad",
          },
        ]
      : [
          {
            label: "SW-01 · New CRCs",
            change: prev ? String(s.sw01_crc - prev.sw01_crc) : "Baseline",
            tone: before ? "neutral" : recovery ? "good" : "bad",
            direction: recovery ? "down" : "up",
          },
          {
            label: "SW-02 · New CRCs",
            change: prev ? String(s.sw02_crc - prev.sw02_crc) : "Baseline",
          },
          { label: "NetApp processing", change: s.volume_ms + " ms" },
        ];
  return (
    <div className="sample-view">
      <SegmentedControl
        fullWidth
        size="sm"
        aria-label="Sample time"
        options={choosePhase}
        value={phase}
        onChange={change}
      />
      <div className="brief-row">
        <span>Write latency</span>
        <Badge>+{s.t_s} s</Badge>
      </div>
      <div className="readings">
        {["a", "b"].map((path) => {
          const key = "probe_" + path + "_ms";
          return (
            <div key={path}>
              <span>files-{path}</span>
              <div className={s[key] > baseline[key] ? "high" : ""}>
                <NumberTicker value={s[key]} duration={340} /> ms
              </div>
            </div>
          );
        })}
      </div>
      <ChangeSummary
        key={phase}
        title={
          snapshot.server ? "Server health" : ha ? "ClusterXL" : "Link health"
        }
        period={before ? "Baseline" : "30 s window"}
        changes={changes}
      />
      <p className="sample-caption">
        {snapshot.server
          ? "SRV-01 waited " +
            s.local_wait_ms +
            " ms locally. No new switch errors."
          : ha
            ? recovery
              ? "CP-02 is in standby again. Both members are synchronized."
              : before
                ? "One gateway is active and the other is ready to take over."
                : "Both probes still succeed. The standby member is down."
            : recovery
              ? "Three consecutive samples show normal latency and no new errors."
              : before
                ? "Both paths started at 5 ms. CRC counters are cumulative."
                : warning
                  ? "SW-01 added " +
                    increments.join(", ") +
                    " CRC errors in successive 30 s windows. Writes were still normal 30 seconds before impact."
                  : "180 new errors on SW-01 coincide with a 235 ms rise on path A."}
      </p>
      <details>
        <summary>Raw sample</summary>
        <CodeBlock
          filename={ha ? "cluster-replay.json" : "telemetry.json"}
          language="json"
          code={JSON.stringify(s, null, 2)}
          wrap
          maxHeight={260}
        />
      </details>
    </div>
  );
}
export function Notes({ handoff, update, save }) {
  const patch = (next) => update((old) => ({ ...old, ...next }));
  return (
    <div className="shift">
      <p>
        Notes stay in this replay. Download the report to keep them before
        switching incidents.
      </p>
      <TextField
        label="Next owner"
        maxLength={60}
        value={handoff.owner}
        onChange={(e) => patch({ owner: e.target.value })}
        placeholder="Team or on-call lead"
      />
      <TagInput
        label="Tags"
        value={handoff.tags}
        onChange={(tags) => patch({ tags })}
        placeholder="Add tag"
        hint="Press Enter to add a tag."
      />
      <TextArea
        label="Handoff note"
        value={handoff.note}
        dir="auto"
        minRows={3}
        maxRows={7}
        counter
        maxLength={700}
        placeholder="What still needs checking?"
        onChange={(e) => patch({ note: e.target.value })}
      />
      <Button onClick={save} variant="secondary">
        Download report with notes
      </Button>
    </div>
  );
}
