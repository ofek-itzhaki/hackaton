import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ThinkingLoader } from "@/components/blocks/thinking-loader";
import { TypedAnswer } from "../investigation/TypedAnswer";
import { type Check, type Investigation, toolName } from "./live";

const noop = () => {};
// What a station is about, until a check names its tool.
const stations = [
  "Comparing write latency",
  "Checking gateway health",
  "Checking switches and hosts",
  "Checking storage latency",
  "Choosing the next step",
];
const phaseOf = (c: Check) => (c.tool ? toolName(c.tool) : stations[c.step]);
const plural = (n: number) => n + (n === 1 ? " check" : " checks");

/** The outcome in words, so it does not depend on colour. */
function outcome(state: Investigation["state"], checks: Check[]) {
  if (state === "idle") return "Not checked yet";
  const done = checks.filter((c) => c.done && !c.failed).length;
  const missed = checks.filter((c) => c.failed).length;
  const head =
    state === "failed"
      ? "Stopped after " + plural(done)
      : missed
        ? "Partial · " + plural(done) + " complete"
        : plural(done) + " complete";
  return missed ? head + " · " + missed + " not checked" : head;
}

/** The investigation as it happens, in one line of text and the current thought. */
export function LiveRun({
  investigation: { state, checks, step, run },
  start,
  starting,
}: {
  investigation: Investigation;
  start: () => void;
  starting: boolean;
}) {
  const running = state === "running";
  const now = checks.at(-1);
  // One phase per check, however many the review makes.
  const phases = checks.length ? checks.map(phaseOf) : [stations[step]];
  // Why before the check, what it found after it.
  const line = now?.done ? now.title : now?.thought;
  return (
    <section
      className={"run-state live-run " + (running ? "active" : "paused")}
      aria-label="Atlas investigation"
    >
      <div className="live-head">
        {running ? (
          <span className="run-title">
            <ThinkingLoader
              size="sm"
              variant="plain"
              phases={phases}
              phase={phases.length - 1}
            />
          </span>
        ) : (
          <b>{outcome(state, checks)}</b>
        )}
        {running && (
          <Badge tone="atlas" live>
            Live
          </Badge>
        )}
      </div>
      {running && line && (
        <div
          className="live-thought"
          key={run?.id + "-" + checks.length + (now?.done ? "-found" : "")}
        >
          <TypedAnswer text={line} animate onDone={noop} />
        </div>
      )}
      {!running && (
        <Button loading={starting} onClick={start}>
          {state === "idle" ? "Start" : "Start again"}
        </Button>
      )}
    </section>
  );
}
