import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ThinkingLoader } from "@/components/ui/thinking-loader";
import { ToolCallCard } from "@/components/ui/tool";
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

/** The investigation as it happens: each thought, the tool it led to, the result. */
export function LiveRun({
  investigation: { state, checks, step, run },
  expanded,
  expand,
  start,
  starting,
  error,
}: {
  investigation: Investigation;
  expanded: boolean;
  expand: (open: boolean) => void;
  start: () => void;
  starting: boolean;
  error?: string;
}) {
  const done = checks.filter((c) => c.done).length;
  const running = state === "running";
  const [before, setBefore] = useState(state);
  const [finale, setFinale] = useState(false);
  if (state !== before) {
    setBefore(state);
    setFinale(before === "running" && state === "completed");
  }
  const open = running || state === "failed" || expanded;
  const tone = running ? "active" : state === "completed" ? "done" : "paused";
  return (
    <section
      id="activity"
      className={"run-state live-run " + tone}
      aria-label="Atlas investigation"
      data-finale={finale || undefined}
    >
      <div className="live-head">
        {running || state === "completed" ? (
          <span className="run-title">
            <ThinkingLoader
              size="sm"
              variant="plain"
              phases={phases}
              phase={step}
              done={!running}
              doneLabel={done + " checks complete"}
            />
          </span>
        ) : (
          <b>{state === "idle" ? "Not checked yet" : "Stopped"}</b>
        )}
        {running && (
          <Badge tone="purple" live>
            Live
          </Badge>
        )}
        {state === "failed" && (
          <Badge tone="warning">
            {done} of {CHECKS}
          </Badge>
        )}
        {state === "completed" && (
          <Button
            variant="ghost"
            size="sm"
            aria-expanded={expanded}
            onClick={() => expand(!expanded)}
          >
            {expanded ? "Hide" : "Details"}
          </Button>
        )}
      </div>
      {running && (
        <div className="run-meter" aria-hidden="true">
          {Array.from({ length: CHECKS }, (_, i) => (
            <i
              key={i}
              className={i < done ? "checked" : i === done ? "checking" : ""}
            />
          ))}
        </div>
      )}
      {open && checks.length > 0 && (
        <ol className="live-log">
          {checks.map((c) => (
            <li key={run?.id + "-" + c.step}>
              {c.thought && !(running && c.done) && (
                <div className="live-thought">
                  <TypedAnswer
                    text={c.thought}
                    animate={!c.done && running}
                    onDone={noop}
                  />
                </div>
              )}
              {c.tool && (
                <ToolCallCard
                  name={c.tool}
                  summary={c.title ?? "Checking…"}
                  status={c.done ? "success" : running ? "running" : "error"}
                  result={c.detail}
                  error="Not finished."
                  openOnError={false}
                />
              )}
            </li>
          ))}
        </ol>
      )}
      {error && <p role="alert">{error}</p>}
      {(state === "idle" || state === "failed") && (
        <Button loading={starting} onClick={start}>
          {state === "idle" ? "Start" : "Start again"}
        </Button>
      )}
    </section>
  );
}
