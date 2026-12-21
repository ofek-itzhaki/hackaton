import type { Schema } from "@/lib/api";
import { NOT_MEASURED } from "./measured";

/*
 * Where the data plane of the lab design sits on the incident map, in percent of the map.
 * The six devices the investigation reads keep their columns. The rest of the design is
 * drawn around them: the upstream on the left, the servers on the right.
 */
type LabDevice = Schema["LabDevice"];
type LabLink = Schema["LabLink"];

/** Left edge to right edge: upstream, gateways, switches, storage, servers. */
export const X = [11, 30, 50, 70, 89];
/** The two rows of the six devices, side A above side B. */
export const ROWS = [20, 76.19];
// Server cables pass the storage column at this height, between the two controllers.
const BUS = 48;

const column: Partial<Record<LabDevice["role"], number>> = {
  upstream: 0,
  gateway: 1,
  switch: 2,
  storage: 3,
  server: 4,
};

// The cables the investigation tour points at, by the names it knows them by.
const keys: Record<string, string> = {
  "CP-01|SW-01": "primary",
  "CP-01|SW-02": "cross",
  "CP-02|SW-02": "backup",
  "CP-02|SW-01": "alternate",
  "CP-01|CP-02": "sync",
  "NA-01|SW-01": "files-a",
  "NA-02|SW-02": "files-b",
};
const pair = (a: string, b: string) => [a, b].sort().join("|");

export type Spot = { id: string; col: number; x: number; y: number };
export type Wire = {
  key?: string;
  kind: LabLink["kind"];
  source: string;
  target: string;
  d: string;
};

const vx = (x: number) => x * 8;
const vy = (y: number) => y * 4.2;

/** Rows for a column of n devices: one in the middle, two on the rows, more spread out. */
function rows(n: number) {
  if (n === 1) return [BUS];
  if (n === 2) return ROWS;
  return Array.from({ length: n }, (_, i) => 13 + (i * 72) / (n - 1));
}

/** Places every data-plane device of the design and draws its cables in a 800 × 420 box. */
export function dataPlane(devices: LabDevice[], links: LabLink[]) {
  const shown = links.filter((l) => l.plane === "data");
  const order = [...new Set(shown.flatMap((l) => [l.source, l.target]))];
  const byId = new Map(devices.map((d) => [d.id, d]));
  const spots = new Map<string, Spot>();
  for (let col = 0; col < X.length; col++) {
    const group = order.filter((id) => column[byId.get(id)!.role] === col);
    rows(group.length).forEach((y, i) =>
      spots.set(group[i], { id: group[i], col, x: X[col], y }),
    );
  }
  const wires: Wire[] = shown.flatMap((l) => {
    const a = spots.get(l.source);
    const b = spots.get(l.target);
    if (!a || !b) return [];
    const [left, right] = a.col <= b.col ? [a, b] : [b, a];
    const x1 = vx(left.x),
      y1 = vy(left.y),
      x2 = vx(right.x),
      y2 = vy(right.y);
    let d: string;
    if (left.col === right.col) d = `M${x1} ${y1}V${y2}`;
    else if (right.col - left.col === 1) {
      const m = (x1 + x2) / 2;
      d = `M${x1} ${y1}C${m} ${y1} ${m} ${y2} ${x2} ${y2}`;
    } else {
      // Through the gap of the column in between, so no cable crosses a device.
      const xb = vx(X[left.col + 1]);
      const yb = vy(BUS);
      const m1 = (x1 + xb) / 2;
      const m2 = (xb + x2) / 2;
      d = `M${x1} ${y1}C${m1} ${y1} ${m1} ${yb} ${xb} ${yb}C${m2} ${yb} ${m2} ${y2} ${x2} ${y2}`;
    }
    return [
      {
        key: keys[pair(l.source, l.target)],
        kind: l.kind,
        source: l.source,
        target: l.target,
        d,
      },
    ];
  });
  return { spots, wires };
}

/** How a device the investigation does not read looks on the map. */
export function standing(device?: Schema["Device"]) {
  const status = device?.status ?? "unknown";
  const bad = ["down", "errors", "slow"].includes(status);
  const known = status !== "unknown";
  const text = known ? status[0].toUpperCase() + status.slice(1) : NOT_MEASURED;
  return { bad, known, text };
}

// Until the design loads, the six devices the investigation reads and their cables.
const six = (id: string, role: LabDevice["role"]): LabDevice => ({
  id,
  name: id,
  role,
  model: "",
  side: "shared",
});
const cable = (
  source: string,
  target: string,
  kind: LabLink["kind"],
): LabLink => ({
  plane: "data",
  source,
  target,
  kind,
});
export const fallback = {
  devices: [
    six("CP-01", "gateway"),
    six("CP-02", "gateway"),
    six("SW-01", "switch"),
    six("SW-02", "switch"),
    six("NA-01", "storage"),
    six("NA-02", "storage"),
  ],
  links: [
    cable("CP-01", "CP-02", "ha_sync"),
    cable("CP-01", "SW-01", "ethernet"),
    cable("CP-01", "SW-02", "ethernet"),
    cable("CP-02", "SW-01", "standby"),
    cable("CP-02", "SW-02", "standby"),
    cable("SW-01", "NA-01", "ethernet"),
    cable("SW-02", "NA-02", "ethernet"),
  ],
};
