import { useLayoutEffect, useEffect, useRef, useState, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { ThinkingLoader } from "@/components/blocks/thinking-loader";
import { ThinkingState } from "./thinking-open";

import { LAST_PHASE, phaseAt, phaseRange, REPLAY_MS } from "./replay";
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

/** The replay as it plays: what is checked now, and what was just found. */
export function Activity({ plan, tick, paused, toggle }) {
  const step = plan[Math.min(tick, plan.length - 1)];
  return (
    <section
      className={"run-state " + (paused ? "paused" : "active")}
      aria-label="Atlas investigation"
    >
      <div className="live-head">
        {paused ? (
          <b>Replay paused</b>
        ) : (
          <span className="run-title">
            <ThinkingLoader
              size="sm"
              variant="plain"
              phases={plan.map((s) => s.label)}
              phase={tick}
            />
          </span>
        )}
        {paused && (
          <Button variant="secondary" size="sm" onClick={toggle}>
            Resume
          </Button>
        )}
      </div>
      <p>
        {paused ? step.label : tick ? plan[tick - 1].finding : "File probes"}
      </p>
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
