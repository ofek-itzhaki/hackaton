import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ThinkingLoader } from "@/components/blocks/thinking-loader";
import { TypedAnswer } from "../investigation/TypedAnswer";
import { CHECKS, type Investigation } from "./live";

const noop = () => {};
const phases = [
  "Comparing write latency",
  "Checking gateway health",
  "Checking switches and hosts",
  "Checking storage latency",
  "Choosing the next step",
];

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
  const done = checks.filter((c) => c.done).length;
  const running = state === "running";
  const now = checks.at(-1);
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
              phase={step}
            />
          </span>
        ) : (
          <b>
            {state === "idle"
              ? "Not checked yet"
              : "Stopped after " + done + " of " + CHECKS + " checks"}
          </b>
        )}
        {running && (
          <Badge tone="atlas" live>
            Live
          </Badge>
        )}
      </div>
      {running && now?.thought && (
        <div className="live-thought" key={run?.id + "-" + now.step}>
          <TypedAnswer text={now.thought} animate={!now.done} onDone={noop} />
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
