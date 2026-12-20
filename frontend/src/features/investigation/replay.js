// A single clock for the chat, topology and route map. Keep the same phase
// boundaries when switching views, even though they have different stop counts.
const START_MS = 1000;
const STOP_MS = 3000;
const RETURN_MS = 1000;
function topology(ha, spares) {
  return [
    ["files-a", "primary", "cross", "files-b"],
    ["CP-01", "sync", "CP-02"],
    [
      spares ? "backup" : "cross",
      "SW-02",
      spares ? "alternate" : "primary",
      "SW-01",
    ],
    ["files-a", "NA-01", "files-b", "NA-02"],
    ha ? ["CP-01", "sync", "CP-02"] : ["NA-01", "files-a", "SW-01"],
    ["decision"],
  ];
}
function routes(ha) {
  return [
    ["station-0"],
    ["route-1", "station-1"],
    ["route-2", "station-2"],
    ["route-3", "station-3"],
    ["recheck", ha ? "station-1" : "station-2"],
    ["station-4"],
  ];
}

const phases = topology(false, true);
const starts = [START_MS];
for (const stops of phases) starts.push(starts.at(-1) + stops.length * STOP_MS);
// Leave an extra second for the report handoff.
starts[phases.length] += 1000;
export const REPLAY_MS = starts.at(-1) + RETURN_MS;
export const LAST_PHASE = phases.length;
// Live runs have five checks. The recording adds a recheck (phase 4) before the
// report, which a live run never performs.
export const livePhase = (step) => (step > 3 ? 5 : step);
// The stretch of the clock that belongs to one phase.
export function phaseRange(phase) {
  if (phase >= LAST_PHASE) return [REPLAY_MS, REPLAY_MS];
  return [starts[phase], starts[phase + 1] - 1];
}
export function phaseAt(ms) {
  if (ms >= REPLAY_MS) return phases.length;
  return starts.slice(1, -1).filter((at) => at <= ms).length;
}

export function itinerary(metro, ha, spares) {
  const groups = metro ? routes(ha) : topology(ha, spares);
  const beats = [{ at: 0, key: "home" }];
  groups.forEach((targets, phase) => {
    const duration = (starts[phase + 1] - starts[phase]) / targets.length;
    targets.forEach((key, index) => {
      const at = starts[phase] + index * duration;
      beats.push({ key, phase, at, reveal: at + Math.round(duration * 0.52) });
    });
  });
  beats.push({ at: starts.at(-1), key: "home" });
  return beats;
}
