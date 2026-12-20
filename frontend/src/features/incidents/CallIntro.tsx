import { useEffect, useRef } from "react";
import type { Schema } from "@/lib/api";
import { TypedAnswer } from "../investigation/TypedAnswer";
import type { Call } from "./calls";

const noop = () => {};
const PAUSE_MS = 450;

/** How every chat opens: Atlas saying that it took the call. */
export function CallIntro({
  incident,
  stage,
  onGreeted,
}: {
  incident: Schema["Incident"];
  /** Only while this call is being taken. Otherwise the greeting is history. */
  stage?: Call["stage"];
  onGreeted: () => void;
}) {
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const greeting = stage === "greeting";
  const answered = stage ? greeting : !!incident.latest_run;
  return (
    <section className="call-intro" aria-label="Incident call">
      <h1 className="sr-only">{incident.title}</h1>
      {answered && (
        <div aria-live="polite">
          <TypedAnswer
            key={greeting ? "now" : "before"}
            text={
              "Got the call from " +
              incident.datacenter_id +
              ". I'm starting the checks."
            }
            animate={greeting}
            onDone={
              greeting
                ? () => {
                    clearTimeout(timer.current);
                    timer.current = setTimeout(onGreeted, PAUSE_MS);
                  }
                : noop
            }
          />
        </div>
      )}
    </section>
  );
}
