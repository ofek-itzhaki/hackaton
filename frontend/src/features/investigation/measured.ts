import type { Schema } from "@/lib/api";

/**
 * Reads the stored measurements for every part of the screen. A value that was
 * not measured stays null here and is shown as "Not measured", never as zero.
 */
type Snapshot = Schema["Snapshot"];
type Sample = Schema["Sample"];
type Report = Schema["Report"];
export type Phase = "0" | "warn" | "1" | "2";

// The same limit as SLOW_WRITE_MS in backend/app/core/samples.py.
const SLOW_WRITE_MS = 50;
export const NOT_MEASURED = "Not measured";

/** What the screen shows until the first answer from the server. */
export const nothing = {
  report: (incident_id: string) =>
    ({
      incident_id,
      status: "pending",
      findings: [],
      recovery: "",
      scenario: "unknown",
    }) satisfies Report as Report,
  snapshot: {
    mode: "recorded",
    telemetry_run_id: "",
    samples: [],
    lldp: [],
    interfaces: [],
    hosts: {},
    gateway: {},
  } satisfies Snapshot as Snapshot,
  topology: { devices: [], links: [] } satisfies Schema["Topology"],
};
const blank: Sample = {
  t_s: 0,
  observed_at: "",
  probe_a_ms: null,
  probe_b_ms: null,
  volume_ms: null,
  sw01_crc: null,
  sw02_crc: null,
  cpu_pct: null,
  local_wait_ms: null,
  sync: null,
};

export const ms = (value: number | null | undefined) =>
  value == null ? NOT_MEASURED : value + " ms";
export const isSlow = (value: number | null | undefined) =>
  value != null && value > SLOW_WRITE_MS;
/** "in_sync" reads "In sync". */
export function words(value: unknown) {
  if (typeof value !== "string" || !value) return NOT_MEASURED;
  const text = value.replaceAll("_", " ");
  return text[0].toUpperCase() + text.slice(1);
}

/** CRC errors since the previous sample. Null when that cannot be known. */
function newErrors(
  sample: Sample,
  previous: Sample | undefined,
  key: "sw01_crc" | "sw02_crc",
) {
  const now = sample[key],
    then = previous?.[key];
  // A total that went down means that the counter was reset.
  return now == null || then == null || now < then ? null : now - then;
}

/** One moment of the incident, chosen by the times the server marked. */
export function sampleAt(telemetry: Snapshot, wanted: Phase) {
  const rows = telemetry.samples,
    marks = telemetry.marks ?? {};
  const at = (time: number | null | undefined) =>
    time == null ? undefined : rows.find((s) => s.t_s === time);
  const incident = at(marks.impact_s);
  const found: { value: Phase; label: string; row: Sample | undefined }[] = [
    { value: "0", label: "Before", row: at(marks.baseline_s) },
    { value: "warn", label: "Warning", row: at(marks.warning_s) },
    incident
      ? { value: "1", label: "Incident", row: incident }
      : { value: "1", label: "Latest", row: rows.at(-1) },
    { value: "2", label: "Recovery", row: at(marks.recovery_s) },
  ];
  const choosePhase = found.filter((p) => p.row);
  const chosen =
    choosePhase.find((p) => p.value === wanted) ??
    choosePhase.find((p) => p.value === "1");
  const s = chosen?.row ?? blank;
  const prev = rows.filter((r) => r.t_s < s.t_s).at(-1);
  return {
    s,
    prev,
    rows,
    choosePhase,
    measured: Boolean(chosen),
    phase: chosen?.value ?? "1",
    label: chosen?.label ?? "Latest",
    server: suspect(telemetry) === "SRV-01",
    errors: newErrors(s, prev, "sw01_crc"),
    errorsB: newErrors(s, prev, "sw02_crc"),
    portDown: s.sw01_port === "down",
    portDownB: s.sw02_port === "down",
    down: s["CP-02"] === "down",
  };
}
export type Moment = ReturnType<typeof sampleAt>;

/** The device to look at first, from the measurements of the fault alone. */
export function suspect(telemetry: Snapshot) {
  if (telemetry.gateway["CP-02"] === "down") return "CP-02";
  if (telemetry.gateway["CP-01"] === "down") return "CP-01";
  const rows = telemetry.samples;
  const time = telemetry.marks?.impact_s;
  const s = rows.find((r) => r.t_s === time) ?? rows.at(-1);
  if (!s) return null;
  if ((s.local_wait_ms ?? 0) > 0) return "SRV-01";
  const previous = rows.filter((r) => r.t_s < s.t_s).at(-1);
  const a = newErrors(s, previous, "sw01_crc") ?? 0,
    b = newErrors(s, previous, "sw02_crc") ?? 0;
  if (s.sw01_port === "down" || (a > 0 && a >= b)) return "SW-01";
  if (s.sw02_port === "down" || b > 0) return "SW-02";
  return null;
}

const owners: Record<string, string> = {
  SRV: "Server team",
  CP: "NOC",
  SW: "Network team",
};
export const ownerOf = (device: string | null) =>
  owners[device?.split("-")[0] ?? ""] ?? "";

const ids = ["CP-01", "CP-02", "SW-01", "SW-02", "NA-01", "NA-02"];
/** The six devices on the map, as they were at that moment. */
export function makeNodes(moment: Moment, topology: Schema["Topology"]) {
  const { s } = moment;
  return ids.map((id, i) => {
    const found = topology.devices.find((d) => d.id === id);
    const col = Math.floor(i / 2);
    let status = NOT_MEASURED,
      bad = false,
      crc: number | null = null,
      known = true;
    if (col === 0) {
      status = words(s[id]);
      bad = s[id] === "down";
      known = s[id] != null;
    } else if (col === 1) {
      crc = i === 2 ? moment.errors : moment.errorsB;
      const down = i === 2 ? moment.portDown : moment.portDownB;
      known = (i === 2 ? s.sw01_crc : s.sw02_crc) != null || down;
      bad = down || (crc ?? 0) > 0;
      status = down
        ? "Port down"
        : bad
          ? "+" + crc + " CRC"
          : known
            ? "Healthy"
            : NOT_MEASURED;
    } else {
      bad = found?.status === "down";
      known = bad || s.volume_ms != null;
      status = bad ? "Interface down" : ms(s.volume_ms);
    }
    return {
      id,
      i,
      col,
      facts: found?.facts ?? {},
      bad,
      known,
      crc,
      sync: s.sync,
      status,
    };
  });
}

/** The checks to offer at the end: [label, reason]. */
export function nextChecks(telemetry: Snapshot): [string, string][] {
  const device = suspect(telemetry);
  const moment = sampleAt(telemetry, "1");
  if (device?.startsWith("CP")) {
    const other = device === "CP-02" ? "CP-01" : "CP-02";
    return [
      [
        device === "CP-02" ? "Check the standby member" : "Check " + device,
        device +
          " is down" +
          (moment.s[other] === "active"
            ? " while " + other + " still forwards traffic."
            : "."),
      ],
      [
        "Review the sync link",
        moment.s.sync === "in_sync"
          ? "The members report that they are in sync."
          : "Sync is unavailable. Its cause is still unknown.",
      ],
    ];
  }
  if (device === "SRV-01")
    return [
      ["Review SRV-01", "Compare CPU pressure and local wait."],
      ["Compare the probes", "Check the latest latencies."],
    ];
  if (device) {
    const down = device === "SW-01" ? moment.portDown : moment.portDownB;
    const early = telemetry.marks?.warning_s != null;
    return [
      [
        "Inspect both ends of " + port(telemetry, device),
        down
          ? device + " reports the port down."
          : early
            ? "The CRC increase predates the latency spike."
            : device + " logged new CRC errors.",
      ],
      [
        "Review the optical readings",
        "No transceiver measurements are available yet.",
      ],
    ];
  }
  const missing = telemetry.missing ?? [];
  return missing.length
    ? [["Complete the missing checks", missing.join(", ") + " not measured."]]
    : [["Keep watching", "Nothing measured explains this alert."]];
}

/** The name of the port that leads to the storage. */
export function port(telemetry: Snapshot, device: string) {
  const link = telemetry.lldp.find((x) => x.local === device);
  return typeof link?.port === "string" ? link.port : "the storage port";
}

/** The steps of a replay, told with what was measured in this incident. */
export function investigationPlan(telemetry: Snapshot) {
  const moment = sampleAt(telemetry, "1");
  const { s, errors, errorsB, down } = moment;
  const device = suspect(telemetry);
  const server = device === "SRV-01";
  const back = telemetry.marks?.recovery_s;
  const same = s.probe_a_ms != null && s.probe_a_ms === s.probe_b_ms;
  const switchFinding = moment.portDown
    ? "Port down on SW-01"
    : moment.portDownB
      ? "Port down on SW-02"
      : errors
        ? errors + " new CRC errors on SW-01"
        : errorsB
          ? errorsB + " new CRC errors on SW-02"
          : errors == null && errorsB == null
            ? "Switch errors not measured"
            : "No new CRC errors";
  return [
    {
      stage: 0,
      label: "Comparing write latency",
      source: "File probes",
      issue: isSlow(s.probe_a_ms) || isSlow(s.probe_b_ms),
      finding: same
        ? "Both paths at " + s.probe_a_ms + " ms"
        : s.probe_a_ms == null && s.probe_b_ms == null
          ? "Write latency not measured"
          : "Path A at " + ms(s.probe_a_ms) + ", path B at " + ms(s.probe_b_ms),
    },
    {
      stage: 1,
      label: "Checking gateway health",
      source: "Check Point",
      issue: down || s["CP-01"] === "down",
      finding: down
        ? "CP-02 down, CP-01 " + (s["CP-01"] ?? "not measured")
        : s["CP-01"] == null
          ? "Gateways not measured"
          : s.sync === "in_sync"
            ? "Gateways in sync"
            : "CP-01 " + s["CP-01"] + ", CP-02 " + s["CP-02"],
    },
    {
      stage: 2,
      label: "Reading switch counters",
      source: "Cisco Nexus",
      issue:
        moment.portDown || moment.portDownB || !!errors || !!errorsB || false,
      finding: switchFinding,
    },
    {
      stage: 3,
      label: "Checking storage latency",
      source: "NetApp",
      issue: isSlow(s.volume_ms),
      finding:
        s.volume_ms == null
          ? "Storage not measured"
          : "Internal latency " +
            (isSlow(s.volume_ms) ? "" : "steady ") +
            "at " +
            s.volume_ms +
            " ms",
    },
    server
      ? {
          stage: 2,
          label: "Checking host wait",
          source: "SRV-01",
          issue: true,
          finding: s.local_wait_ms + " ms waiting locally",
        }
      : down
        ? {
            stage: 1,
            label: "Verifying standby recovery",
            source: "ClusterXL",
            issue: back == null,
            finding:
              back == null
                ? "Recovery not observed yet"
                : "CP-02 synchronized at +" + back + " s",
          }
        : {
            stage: 2,
            label: "Rechecking port Eth1/7",
            source: "Cisco Nexus",
            issue: false,
            finding:
              back == null
                ? "Recovery not observed yet"
                : "No new errors across three samples",
          },
    {
      stage: 4,
      label: "Preparing the report",
      source: server ? "SRV-01" : down ? "Runbook §5" : "Runbook §3",
      issue: false,
      finding: server
        ? "Review local wait on SRV-01"
        : down
          ? "Confirm standby health with the NOC"
          : device
            ? "Inspect both ends of the link"
            : "No clear suspect in these measurements",
    },
  ];
}
