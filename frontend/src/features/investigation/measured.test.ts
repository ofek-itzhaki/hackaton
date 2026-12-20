import { expect, it } from "vitest";
import type { Schema } from "@/lib/api";
import {
  investigationPlan,
  makeNodes,
  nextChecks,
  nothing,
  sampleAt,
  suspect,
} from "./measured";
import { caption } from "./speech";

const empty: Schema["Sample"] = {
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
const row = (t_s: number, values: object): Schema["Sample"] => ({
  ...empty,
  t_s,
  probe_a_ms: 5,
  probe_b_ms: 5,
  sw01_crc: 600,
  sw02_crc: 18,
  ...values,
});
// A live case: servers and switches are connected, gateways and storage are not.
const live = (
  samples: Schema["Sample"][],
  marks: object,
): Schema["Snapshot"] => ({
  ...nothing.snapshot,
  mode: "live",
  samples,
  marks,
  missing: ["CP-01", "CP-02", "NA-01", "NA-02"],
});
const network = live(
  [
    row(0, {}),
    row(90, { sw01_crc: 650 }),
    row(120, { sw01_crc: 700, probe_a_ms: 310 }),
  ],
  { baseline_s: 0, warning_s: 90, impact_s: 120 },
);

it("shows the numbers of this incident, in any position of the list", () => {
  const moment = sampleAt(network, "1");
  expect(moment.s.t_s).toBe(120);
  expect(moment.errors).toBe(50);
  // No recovery was observed, so it cannot be chosen.
  expect(moment.choosePhase.map((p) => p.label)).toEqual([
    "Before",
    "Warning",
    "Incident",
  ]);
  expect(suspect(network)).toBe("SW-01");
  const findings = investigationPlan(network).map((p) => p.finding);
  expect(findings).toEqual([
    "Path A at 310 ms, path B at 5 ms",
    "Gateways not measured",
    "50 new CRC errors on SW-01",
    "Storage not measured",
    "Recovery not observed yet",
    "Inspect both ends of the link",
  ]);
});

it("does not call an unmeasured device healthy", () => {
  const nodes = makeNodes(sampleAt(network, "1"), nothing.topology);
  expect(nodes.map((n) => [n.id, n.status, n.known])).toEqual([
    ["CP-01", "Not measured", false],
    ["CP-02", "Not measured", false],
    ["SW-01", "+50 CRC", true],
    ["SW-02", "Healthy", true],
    ["NA-01", "Not measured", false],
    ["NA-02", "Not measured", false],
  ]);
});

it("names a port that is down", () => {
  const down = live([row(0, {}), row(30, { sw01_port: "down" })], {
    baseline_s: 0,
    impact_s: 30,
  });
  expect(suspect(down)).toBe("SW-01");
  expect(makeNodes(sampleAt(down, "1"), nothing.topology)[2]).toMatchObject({
    status: "Port down",
    bad: true,
  });
});

it("opens before anything was measured", () => {
  const moment = sampleAt(nothing.snapshot, "1");
  expect(moment.measured).toBe(false);
  expect(suspect(nothing.snapshot)).toBeNull();
  expect(nextChecks(nothing.snapshot)).toHaveLength(1);
  const said = ["CP-01", "SW-01", "NA-02", "station-0", "route-3"].map(
    (key) => caption(key, 1, false, nothing.snapshot)?.result,
  );
  expect(new Set(said)).toEqual(new Set(["Not measured"]));
});
