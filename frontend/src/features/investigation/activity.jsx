import { useLayoutEffect, useEffect, useRef, useState, useMemo } from "react";
import { ThinkingLoader } from "@/components/ui/thinking-loader";
import { ThinkingState } from "./thinking-open";

import { LAST_PHASE, phaseAt, phaseRange, REPLAY_MS } from "./replay";
export function investigationPlan(ha, server) {
  return [
    {
      stage: 0,
      label: "Comparing write latency",
      source: "File probes",
      finding: ha ? "Both paths at 5 ms" : "Path A at 240 ms, path B at 5 ms",
    },
    {
      stage: 1,
      label: "Checking gateway health",
      source: "Check Point",
      finding: ha ? "CP-02 down, CP-01 active" : "Gateways in sync",
    },
    {
      stage: 2,
      label: "Reading switch counters",
      source: "Cisco Nexus",
      finding:
        ha || server ? "No new CRC errors" : "180 new CRC errors on SW-01",
    },
    {
      stage: 3,
      label: "Checking storage latency",
      source: "NetApp",
      finding: "Internal latency steady at 3 ms",
    },
    server
      ? {
          stage: 2,
          label: "Checking host wait",
          source: "SRV-01",
          finding: "235 ms waiting locally",
        }
      : ha
        ? {
            stage: 1,
            label: "Verifying standby recovery",
            source: "ClusterXL",
            finding: "CP-02 synchronized at +90 s",
          }
        : {
            stage: 2,
            label: "Rechecking port Eth1/7",
            source: "Cisco Nexus",
            finding: "No new errors across three samples",
          },
    {
      stage: 4,
      label: "Preparing the report",
      source: server ? "SRV-01" : ha ? "Runbook §5" : "Runbook §3",
      finding: server
        ? "Review local wait on SRV-01"
        : ha
          ? "Confirm standby health with the NOC"
          : "Inspect both ends of the link",
    },
  ];
}

/**
 * One clock for the map, the routes and Atlas. Without a phase it plays the
 * recording. With a phase it follows a live run: it moves inside that phase,
 * waits at its end, and continues when the next event changes the phase.
 */
export function useReplay(phase = null, frozen = false) {
  const live = phase !== null;
  const [ms, setMs] = useState(0);
  const [held, setHeld] = useState(false);
  const elapsed = useRef(0);
  const paused = live ? frozen : held;
  const done = live ? phase >= LAST_PHASE : ms >= REPLAY_MS;
  const clock = useRef({ read: () => 0, cap: Infinity });
  useLayoutEffect(() => {
    const [floor, cap] = live ? phaseRange(phase) : [0, REPLAY_MS];
    if (elapsed.current < floor || elapsed.current > cap)
      elapsed.current = floor;
    clock.current.cap = live ? cap : Infinity;
    clock.current.read = () => elapsed.current;
    if (paused || done) return;
    const start = performance.now() - elapsed.current;
    const read = () => Math.min(cap, performance.now() - start);
    clock.current.read = read;
    const refresh = () => {
      elapsed.current = read();
      setMs(Math.floor(elapsed.current / 1000) * 1000);
    };
    const id = setInterval(refresh, 200);
    return () => {
      clearInterval(id);
      elapsed.current = read();
      clock.current.read = () => elapsed.current;
    };
  }, [paused, done, live, phase]);
  function restart() {
    elapsed.current = 0;
    setMs(0);
    setHeld(false);
  }
  const play = () => (done ? restart() : setHeld(false));
  return {
    clock,
    tick: live ? phase : phaseAt(ms),
    seconds: Math.floor(ms / 1000),
    done,
    paused,
    play,
    restart,
    toggle: () => (paused || done ? play() : setHeld(true)),
  };
}

export function Activity({
  plan,
  tick,
  seconds,
  paused,
  select,
  report,
  recovery,
  toggle,
  expanded,
  expand,
}) {
  const done = tick === plan.length;
  const index = Math.min(tick, plan.length - 1);
  const step = plan[index];
  const text = done
    ? plan.length + " checks complete"
    : paused
      ? "Investigation paused"
      : step.label;
  const duration =
    String(Math.floor(seconds / 60)).padStart(2, "0") +
    ":" +
    String(seconds % 60).padStart(2, "0");
  const activity = done ? "done" : paused ? "paused" : "active";
  return (
    <section
      id="activity"
      className={"run-state " + activity}
      aria-label="Atlas investigation"
    >
      <button
        className="run-title"
        aria-expanded={expanded}
        aria-controls="replay-log"
        onClick={() => expand(!expanded)}
      >
        {paused ? (
          <span className="pause-mark" aria-hidden="true">
            Ⅱ
          </span>
        ) : null}
        {paused ? (
          <b>{text}</b>
        ) : (
          <ThinkingLoader
            size="sm"
            variant="plain"
            phases={plan.map((s) => s.label)}
            phase={index}
            done={done}
            doneLabel={text}
          />
        )}
        <time aria-label={seconds + " seconds of replay"}>{duration}</time>
        <svg aria-hidden="true" width="14" height="14" viewBox="0 0 16 16">
          <path
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            d="M3 6l5 5 5-5"
          />
        </svg>
      </button>
      {!done && (
        <div className="run-meter" aria-hidden="true">
          {plan.map((s, i) => (
            <i
              key={i}
              className={i < tick ? "checked" : i === tick ? "checking" : ""}
            />
          ))}
        </div>
      )}
      {!done && (
        <div className="run-note">
          {paused
            ? step.label
            : tick === 0
              ? "File probes"
              : plan[tick - 1].finding}
          {paused && <button onClick={toggle}>Resume</button>}
        </div>
      )}
      <div id="replay-log" hidden={!expanded}>
        <ol>
          {plan.slice(0, tick + (done ? 0 : 1)).map((r, i) => (
            <li key={i}>
              <button
                onClick={() =>
                  i === 4 && i < tick ? recovery() : select(r.stage)
                }
              >
                <span className="mark" aria-hidden="true">
                  {tick > i ? "✓" : paused ? "Ⅱ" : "•"}
                </span>
                <span>
                  <b>{r.source}</b>
                  <span>{tick > i ? r.finding : r.label}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      </div>
      {done && (
        <>
          <div className="run-links">
            <button onClick={report}>Report</button>
            <button onClick={recovery}>Recovery</button>
            <button onClick={() => select(4)}>Next steps</button>
          </div>
        </>
      )}
    </section>
  );
}

const names = {
  read_runbook: "Runbook",
  compare_probes: "File probes",
  get_port_counters: "Cisco Nexus",
  cluster_state: "Check Point",
  get_volume_health: "NetApp",
};
export function ReplyProgress({ answer, onReady }) {
  const steps = useMemo(() => {
    const sources = answer.sources.map((s) => ({
      label: names[s.title] || s.title,
    }));
    return [
      sources.length
        ? { kind: "search", label: "Checking sources", sources }
        : { kind: "step", label: "Checking available data" },
      { kind: "step", label: "Preparing a reply" },
    ];
  }, [answer]);
  const delivered = useRef(false);
  function finish() {
    if (delivered.current) return;
    delivered.current = true;
    onReady();
  }
  useEffect(() => {
    // Always release the local reply, even if an optional animation is interrupted.
    const id = setTimeout(finish, ThinkingState ? 5000 : 1750);
    return () => clearTimeout(id);
  }, []);
  return (
    <div className="reply-state">
      {ThinkingState ? (
        <ThinkingState
          steps={steps}
          stepMs={850}
          doneLabel="Answer ready"
          onDone={finish}
          loop={false}
        />
      ) : (
        <>
          <ThinkingLoader
            size="sm"
            variant="plain"
            phases={steps.map((s) => s.label)}
            interval={850}
            loop={false}
          />
          {steps[0].sources?.length > 0 && (
            <div className="reply-sources">
              {steps[0].sources.map((s) => s.label).join(" · ")}
            </div>
          )}
        </>
      )}
    </div>
  );
}
