import { Badge } from "@/components/ui/badge";
import { ChangeSummary } from "@/components/blocks/change-summary";
import { CodeBlock } from "@/components/blocks/code-block";
import { EmptyState } from "@/components/ui/empty";
import { NumberTicker } from "@/components/blocks/number-ticker";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { NOT_MEASURED, isSlow, ms } from "./measured";

const count = (errors) => (errors == null ? NOT_MEASURED : String(errors));

/** Before, warning, incident and recovery, side by side for one incident. */
export function Samples({ ha, snapshot, change }) {
  const { s, choosePhase, phase } = snapshot;
  if (!snapshot.measured)
    return (
      <EmptyState
        bare
        title="Nothing was measured yet"
        text="Samples appear when an investigation starts."
      />
    );
  const recovery = phase === "2";
  const before = phase === "0";
  const crc = (errors) => (before ? "Baseline" : count(errors));
  const changes = snapshot.server
    ? [
        {
          label: "CPU on SRV-01",
          change: s.cpu_pct == null ? NOT_MEASURED : s.cpu_pct + "%",
        },
        { label: "Local wait", change: ms(s.local_wait_ms) },
        { label: "New CRCs", change: crc(snapshot.errors) },
      ]
    : ha
      ? [
          { label: "CP-01", change: s["CP-01"] ?? NOT_MEASURED },
          {
            label: "CP-02",
            change: s["CP-02"] ?? NOT_MEASURED,
            tone: before ? "neutral" : recovery ? "good" : "bad",
          },
          {
            label: "State sync",
            change: s.sync?.replaceAll("_", " ") ?? NOT_MEASURED,
            tone: before ? "neutral" : recovery ? "good" : "bad",
          },
        ]
      : [
          {
            label: "SW-01 · New CRCs",
            change: crc(snapshot.errors),
            tone: snapshot.errors ? "bad" : recovery ? "good" : "neutral",
            direction: recovery ? "down" : "up",
          },
          {
            label: "SW-02 · New CRCs",
            change: crc(snapshot.errorsB),
          },
          { label: "NetApp processing", change: ms(s.volume_ms) },
        ];
  return (
    <div className="sample-view">
      <SegmentedControl
        fullWidth
        size="sm"
        aria-label="Sample time"
        options={choosePhase}
        value={phase}
        onChange={change}
      />
      <div className="brief-row">
        <span>Write latency</span>
        <Badge>+{s.t_s} s</Badge>
      </div>
      <div className="readings">
        {["a", "b"].map((path) => {
          const key = "probe_" + path + "_ms";
          return (
            <div key={path}>
              <span>files-{path}</span>
              <div className={isSlow(s[key]) ? "high" : ""}>
                {s[key] == null ? (
                  NOT_MEASURED
                ) : (
                  <>
                    <NumberTicker value={s[key]} duration={340} /> ms
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
      <ChangeSummary
        key={phase}
        title={
          snapshot.server ? "Server health" : ha ? "ClusterXL" : "Link health"
        }
        period={before ? "Baseline" : "30 s window"}
        changes={changes}
      />
      <details>
        <summary>Raw sample</summary>
        <CodeBlock
          filename={ha ? "cluster-replay.json" : "telemetry.json"}
          language="json"
          code={JSON.stringify(s, null, 2)}
          wrap
          maxHeight={260}
        />
      </details>
    </div>
  );
}
