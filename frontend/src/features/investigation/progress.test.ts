import { expect, it } from "vitest";
import type { Schema } from "@/lib/api";
import type { Check } from "../incidents/live";
import {
  countFindings,
  effort,
  furthestStep,
  livePlan,
  reachedStation,
} from "./progress";

const labels = ["Impact", "Gateways", "Switches", "Storage", "Decision"];
const checks: Check[] = [
  { step: 0, tool: "probe", title: "240 ms", done: true },
  { step: 2, tool: "fabric", title: "180 CRC", done: true },
  {
    step: 2,
    tool: "cpu",
    title: "Not checked · The telemetry service is unavailable",
    done: true,
    failed: true,
  },
  {
    step: 3,
    tool: "volume",
    title: "Errors rejected",
    done: true,
    failed: true,
  },
  { step: 0, tool: "probe", done: false },
];

it("shows a failed check as not checked, never as a fault", () => {
  const plan = livePlan(checks, labels);
  expect(plan.map((p) => [p.label, p.finding, p.issue])).toEqual([
    ["Impact", "240 ms", undefined],
    ["Switches", "180 CRC", undefined],
    [
      "Switches · check 2",
      "Not checked · The telemetry service is unavailable",
      false,
    ],
    ["Storage", "Not checked · Errors rejected", false],
  ]);
  expect(reachedStation(checks, 2)).toBe(true);
  // Storage only failed, so it was not reached.
  expect(reachedStation(checks, 3)).toBe(false);
});

it("never moves the step indicator back when a station is checked again", () => {
  expect(furthestStep(checks, 0)).toBe(3);
  expect(furthestStep([], 0)).toBe(0);
});

const finding = (tool: string): Schema["Finding"] => ({
  title: tool ? "Slow" : "Not checked",
  text: "",
  tool,
  result: {},
  question: "",
  answer: "",
});
const report: Schema["Report"] = {
  incident_id: "INC-0043",
  status: "complete",
  scenario: "unknown",
  findings: [finding("probe"), finding(""), finding("fabric"), finding("")],
  recovery: "",
};

it("counts only findings with evidence", () => {
  expect(countFindings(report.findings)).toBe(2);
});

it("shows checks and time only when the review measured them", () => {
  expect(effort(report)).toBeNull();
  expect(effort({ ...report, checks: 7, duration_s: 41.6 })).toBe(
    "7 checks · 42 s",
  );
  expect(effort({ ...report, checks: 1, duration_s: 130 })).toBe(
    "1 check · 2 min 10 s",
  );
});
