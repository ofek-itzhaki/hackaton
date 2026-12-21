import { cn } from "cn";
import { Button } from "@/components/ui/button";
import type { Schema } from "@/lib/api";

/*
 * The lab as designed, drawn one plane at a time. The Devices page and the incident map
 * draw the same devices and cables from it.
 */
export type Plane = Schema["LabLink"]["plane"];
export type Role = Schema["LabDevice"]["role"];
export type Kind = Schema["LabLink"]["kind"];
export type LabDevice = Schema["LabDevice"];
export type LabLink = Schema["LabLink"];

export const planes: { value: Plane; label: string; note: string }[] = [
  {
    value: "data",
    label: "Data and HA",
    note: "Servers use LACP over vPC, one 25G port to each switch. The CP-HA virtual IPs are the gateways of VLANs 100, 110, 201 and 202.",
  },
  {
    value: "san",
    label: "SAN fabrics",
    note: "32G FC, no ISL between the fabrics. Single-initiator zones: each initiator sees both NetApp nodes on its fabric, four paths per LUN with ALUA.",
  },
  {
    value: "management",
    label: "Out-of-band",
    note: "Management network 10.10.10.0/24. Every management port, iDRAC, CIMC, NetApp e0M and PDU card. The vPC keepalive between SW-01 and SW-02 runs over mgmt0.",
  },
];

// Left to right, the roles each column of a plane holds.
const columns: Record<Plane, Role[][]> = {
  // Storage and servers share a column, so no cable crosses a device.
  data: [["upstream"], ["gateway"], ["switch"], ["storage", "server"]],
  san: [["storage"], ["switch"], ["server"]],
  management: [
    ["core", "power"],
    ["oob_switch"],
    ["switch", "gateway", "management", "storage", "server"],
  ],
};

export const styles: Record<
  Kind,
  { label: string; className: string; width: number; dash?: string }
> = {
  ethernet: {
    label: "Ethernet",
    className: "stroke-muted-foreground",
    width: 1.5,
  },
  standby: {
    label: "Standby member",
    className: "stroke-border-strong",
    width: 1.5,
    dash: "6 4",
  },
  vpc_peer: {
    label: "vPC peer-link",
    className: "stroke-foreground",
    width: 4,
  },
  ha_sync: {
    label: "ClusterXL sync",
    className: "stroke-brand",
    width: 2,
    dash: "2 4",
  },
  cluster: {
    label: "ONTAP cluster",
    className: "stroke-success",
    width: 2,
    dash: "2 4",
  },
  fc_a: {
    label: "FC fabric A",
    className: "stroke-ring",
    width: 2,
    dash: "6 4",
  },
  fc_b: {
    label: "FC fabric B",
    className: "stroke-ring/45",
    width: 2,
    dash: "6 4",
  },
  oob: {
    label: "Management copper",
    className: "stroke-warning-mark",
    width: 1,
  },
  uplink: { label: "Uplink", className: "stroke-warning", width: 2 },
};

// Pixels of the drawing. A column holds devices of the same role.
const W = 168;
const H = 68;
const GAP = 88;
const PITCH = 88;
const PAD = 8;

export type Placed = LabDevice & { x: number; y: number; col: number };

/** Places the devices of one plane in columns, each column centred on the tallest. */
export function layout(plane: Plane, devices: LabDevice[], links: LabLink[]) {
  const shown = links.filter((l) => l.plane === plane);
  // Order inside a column follows the cabling, so port 1 sits above port 2.
  const order = [...new Set(shown.flatMap((l) => [l.source, l.target]))];
  const byId = new Map(devices.map((d) => [d.id, d]));
  const groups = columns[plane].map((roles) =>
    order
      .map((id) => byId.get(id))
      .filter((d): d is LabDevice => !!d && roles.includes(d.role)),
  );
  const height = Math.max(...groups.map((g) => g.length)) * PITCH;
  const placed = new Map<string, Placed>();
  groups.forEach((group, col) => {
    // A short column stays together instead of stretching over the whole height.
    const pitch = Math.min(height / group.length, PITCH * 1.5);
    const top = (height - pitch * group.length) / 2;
    group.forEach((d, i) =>
      placed.set(d.id, {
        ...d,
        col,
        x: PAD + col * (W + GAP),
        y: PAD + top + (i + 0.5) * pitch - H / 2,
      }),
    );
  });
  return {
    placed,
    links: shown.filter((l) => placed.has(l.source) && placed.has(l.target)),
    width: groups.length * W + (groups.length - 1) * GAP + PAD * 2,
    height: height + PAD * 2,
  };
}

/** A cable between two devices: a curve between columns, a straight drop inside one. */
function wire(a: Placed, b: Placed) {
  if (a.col === b.col) {
    const [top, bottom] = a.y < b.y ? [a, b] : [b, a];
    const x = top.x + W / 2;
    return `M ${x} ${top.y + H} L ${x} ${bottom.y}`;
  }
  const [left, right] = a.col < b.col ? [a, b] : [b, a];
  const x1 = left.x + W;
  const y1 = left.y + H / 2;
  const x2 = right.x;
  const y2 = right.y + H / 2;
  const mid = (x1 + x2) / 2;
  return `M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`;
}

/** Status shown on a device: a dot and, when given, a line in place of the address. */
export type Mark = {
  tone: "success" | "danger" | "neutral";
  label: string;
  line?: string;
};

const dots = {
  success: "bg-success",
  danger: "bg-destructive",
  neutral: "bg-muted-foreground",
};

/** One plane drawn at its own size: cables under, devices over. */
export function LabDrawing({
  map,
  focus,
  onSelect,
  marks = {},
  className,
}: {
  map: ReturnType<typeof layout>;
  focus: string | null;
  onSelect: (id: string | null) => void;
  marks?: Record<string, Mark>;
  className?: string;
}) {
  const near = new Set(
    focus
      ? map.links
          .filter((l) => l.source === focus || l.target === focus)
          .flatMap((l) => [l.source, l.target])
      : [],
  );
  return (
    <div
      className={cn("relative mx-auto", className)}
      style={{ width: map.width, height: map.height }}
    >
      <svg
        aria-hidden="true"
        className="absolute inset-0 overflow-visible"
        width={map.width}
        height={map.height}
      >
        {map.links.map((l, i) => {
          const style = styles[l.kind];
          const lit = !focus || l.source === focus || l.target === focus;
          return (
            <path
              key={i}
              d={wire(map.placed.get(l.source)!, map.placed.get(l.target)!)}
              fill="none"
              strokeWidth={style.width}
              strokeDasharray={style.dash}
              strokeLinecap="round"
              className={cn(
                style.className,
                "transition-opacity duration-200 motion-reduce:transition-none",
                lit ? "opacity-100" : "opacity-10",
              )}
            />
          );
        })}
      </svg>
      {[...map.placed.values()].map((d) => {
        const mark = marks[d.id];
        return (
          <Button
            key={d.id}
            variant="secondary"
            data-device={d.id}
            aria-pressed={focus === d.id}
            aria-label={[d.name, d.model, mark?.label]
              .filter(Boolean)
              .join(" · ")}
            onClick={() => onSelect(focus === d.id ? null : d.id)}
            className={cn(
              "pointer-events-auto absolute h-auto flex-col items-stretch justify-start gap-0 overflow-hidden px-3 py-2 text-left whitespace-normal active:scale-100",
              focus && !near.has(d.id) && "opacity-40",
            )}
            style={{ left: d.x, top: d.y, width: W, height: H }}
          >
            <span className="flex items-center gap-1.5">
              <span className="truncate text-sm font-semibold">{d.name}</span>
              {mark && (
                <span
                  className={cn(
                    "size-1.5 shrink-0 rounded-full",
                    dots[mark.tone],
                  )}
                  title={mark.label}
                />
              )}
              {d.rack && (
                <span className="ml-auto shrink-0 text-2xs text-muted-foreground">
                  {d.rack} {d.unit}
                </span>
              )}
            </span>
            <span className="truncate text-xs font-normal text-muted-foreground">
              {d.model}
            </span>
            <span
              className={cn(
                "truncate text-2xs font-normal",
                mark?.line
                  ? mark.tone === "danger"
                    ? "text-destructive"
                    : "text-muted-foreground"
                  : "font-mono text-muted-foreground",
              )}
            >
              {mark?.line ?? d.mgmt_ip ?? d.id}
            </span>
          </Button>
        );
      })}
    </div>
  );
}

/** The kinds of cable a plane shows. */
export function Legend({
  map,
  className,
}: {
  map: ReturnType<typeof layout>;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap gap-x-4 gap-y-1", className)}>
      {[...new Set(map.links.map((l) => l.kind))].map((k) => (
        <span
          key={k}
          className="flex items-center gap-1.5 text-xs text-muted-foreground"
        >
          <svg aria-hidden="true" width="24" height="8">
            <path
              d="M 2 4 L 22 4"
              strokeWidth={styles[k].width}
              strokeDasharray={styles[k].dash}
              strokeLinecap="round"
              className={styles[k].className}
            />
          </svg>
          {styles[k].label}
        </span>
      ))}
    </div>
  );
}
