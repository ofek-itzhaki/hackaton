import { expect, it } from "vitest";
import type { Schema } from "@/lib/api";
import { parseRoute } from "@/lib/route";
import { readChecks, readState, toolName } from "./live";

const events: Schema["Event"][] = [
  { seq: 1, type: "investigation.started", label: "Start" },
  { seq: 2, type: "agent.thinking", label: "Compare", step: 0 },
  { seq: 3, type: "tool.started", label: "probe", step: 0 },
  { seq: 4, type: "tool.completed", label: "Slow", detail: "240", step: 0 },
  { seq: 5, type: "agent.thinking", label: "Gateways next", step: 1 },
];
const run: Schema["Run"] = {
  id: "a",
  incident_id: "INC-0043",
  status: "running",
  created_at: "",
};

it("folds events into checks while a run is in progress", () => {
  expect(readChecks(events)).toEqual([
    {
      step: 0,
      thought: "Compare",
      tool: "probe",
      title: "Slow",
      detail: "240",
      done: true,
    },
    { step: 1, thought: "Gateways next", done: false },
  ]);
  expect(readState(run, events)).toBe("running");
  expect(readState(undefined)).toBe("idle");
});

it("keeps every check of a station, in the order they happened", () => {
  const model: Schema["Event"][] = [
    { seq: 1, type: "agent.thinking", label: "Network?", step: 2 },
    { seq: 2, type: "tool.started", label: "get_nd_fabric", step: 2 },
    { seq: 3, type: "tool.completed", label: "180 CRC", step: 2 },
    { seq: 4, type: "tool.started", label: "get_cpu_information", step: 2 },
    { seq: 5, type: "tool.started", label: "servers_compare_writes", step: 0 },
    {
      seq: 6,
      type: "tool.completed",
      label: "Not checked",
      step: 2,
      failed: true,
    },
    { seq: 7, type: "tool.completed", label: "240 ms", step: 0 },
  ];
  expect(readChecks(model)).toEqual([
    {
      step: 2,
      thought: "Network?",
      tool: "get_nd_fabric",
      title: "180 CRC",
      detail: undefined,
      done: true,
    },
    {
      step: 2,
      tool: "get_cpu_information",
      title: "Not checked",
      detail: undefined,
      done: true,
      failed: true,
    },
    {
      step: 0,
      tool: "servers_compare_writes",
      title: "240 ms",
      detail: undefined,
      done: true,
    },
  ]);
});

it("keeps every alert note in order, also when the station changes", () => {
  const model: Schema["Event"][] = [
    { seq: 1, type: "agent.thinking", label: "Comparing", step: 0 },
    { seq: 2, type: "tool.started", label: "probe", step: 0 },
    { seq: 3, type: "tool.completed", label: "240 ms", step: 0 },
    {
      seq: 4,
      type: "agent.thinking",
      label: "New alert · Flap · SW-01",
      step: 0,
    },
    {
      seq: 5,
      type: "agent.thinking",
      label: "New alert · Loss · SW-02",
      step: 0,
    },
    { seq: 6, type: "agent.thinking", label: "Checking the network", step: 2 },
    { seq: 7, type: "tool.started", label: "get_nd_fabric", step: 2 },
  ];
  const checks = readChecks(model);
  expect(checks.map((c) => c.thought)).toEqual([
    "Comparing",
    "New alert · Flap · SW-01",
    "New alert · Loss · SW-02",
    "Checking the network",
  ]);
  expect(checks.filter((c) => c.note)).toHaveLength(2);
  // The tool joins the thought of its station, not a note.
  expect(checks.at(-1)).toMatchObject({ step: 2, tool: "get_nd_fabric" });
});

it("names tools in words, also ones added later", () => {
  expect(toolName("get_cpu_information")).toBe("Checking server load");
  expect(toolName("read_new_source")).toBe("Read new source");
});

it("ends with the terminal event even if the run row is stale", () => {
  const end = { seq: 6, type: "investigation.failed", label: "x" } as const;
  expect(readState(run, [...events, end])).toBe("failed");
});

it("reads the incident and its library from the address", () => {
  expect(parseRoute("")).toEqual({ page: "home" });
  // Addresses of the removed datacenter pages lead to the newest chat.
  expect(parseRoute("#dc/DC-01")).toEqual({ page: "home" });
  expect(parseRoute("#incident/INC-0043/library")).toEqual({
    page: "incident",
    id: "INC-0043",
    library: true,
  });
});
