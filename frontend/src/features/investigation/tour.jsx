import { links } from "@/lib/route";
import { ago } from "@/lib/time";
import { CallIntro } from "../incidents/CallIntro";
import { LiveRun } from "../incidents/LiveRun";
import { useStartRun } from "../incidents/mutations";
import { CHECKS } from "../incidents/live";
import { LAST_PHASE, livePhase } from "./replay";
import { useAskAtlas, useRunNextCheck } from "../agent/mutations";
import { KnowledgePanel } from "../knowledge/KnowledgePanel";
import { UsedKnowledge } from "../knowledge/UsedKnowledge";
import { collectUsed } from "../knowledge/used";
import { SourcePanel } from "../integrations/SourcePanel";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  DeviceMenu,
  DevicePreview,
  Options,
  MapOptions,
  Explorer,
  Samples,
  Notes,
  panels,
} from "./investigation";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Separator } from "@/components/ui/separator";
import {
  investigationPlan,
  makeNodes,
  ownerOf,
  sampleAt,
  suspect,
} from "./measured";
import { Routes } from "./routes";
import { useAutoScroll } from "./autoscroll";
import { AtlasFlight } from "./flight";
import { ReportCard } from "./ReportCard";
import { SidePanel, MapNotes } from "./SidePanel";
import { Composer, Conversation } from "./Conversation";
import {
  patchThread,
  readThread,
  sendQuestion,
  useThread,
  wasAsked,
} from "./thread";
import { Activity, useReplay } from "./activity";
import { ProgressTracker } from "@/components/ui/progress";
import { SegmentedControl } from "@/components/ui/segmented-control";

import { Tooltip } from "@/components/ui/tooltip";

// Long enough for Atlas to fly home and the finale to play.
const REPORT_DELAY_MS = 1900;
// These stay open while the reader moves around the map.
const lasting = (panel) => panel === "report" || panel === "knowledge";
const labels = ["Impact", "Gateways", "Switches", "Storage", "Decision"];
const reportSteps = [
  "Review both gateway states",
  "Check interface counters",
  "Confirm service recovery",
];
const glyphs = {
  report: "M5 3h10l4 4v14H5z M14 3v6h5 M9 13h6 M9 17h5",
  arrow: "M12 19V5m-6 6 6-6 6 6",
  right: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  fit: "M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5",
  minus: "M5 12h14",
  plus: "M5 12h14M12 5v14",
  pause: "M8 5v14M16 5v14",
  play: "M7 4l12 8-12 8Z",
  replay: "M3 5v6h6M3.2 11a9 9 0 1 1 2.5 7.4",
  cross: "M6 6l12 12M18 6 6 18",
  check: "M5 13l4 4L19 7",
  target:
    "M12 2v4m0 12v4M2 12h4m12 0h4M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  link: "M6 7h3a3 3 0 0 1 3 3v4a3 3 0 0 0 3 3h3M2 5h4v4H2zM18 15h4v4h-4z",
  reply: "M6 17 18 5M7 5h11v11",
  list: "M8 6h12M8 12h12M8 18h12M3 6h.5M3 12h.5M3 18h.5",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
};
function Icon({ name, size = 16 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      viewBox="0 0 24 24"
    >
      <path d={glyphs[name]} />
    </svg>
  );
}
function Control({ name, label, action, disabled, children }) {
  return (
    <Tooltip content={label}>
      <button
        className="ctrl"
        aria-label={label}
        disabled={disabled}
        onClick={action}
      >
        {children || <Icon name={name} size={17} />}
      </button>
    </Tooltip>
  );
}
function DeviceMark({ column }) {
  return (
    <svg className="vendor" viewBox="0 0 48 48" aria-hidden="true">
      {column === 0 ? (
        <g fill="none" stroke="#c8326e" strokeWidth="3" strokeLinejoin="round">
          <path fill="#ffedf6" d="M24 4 40 10v11q0 14-16 22Q8 35 8 21V10Z" />
          <path d="m17 23 5 5 10-11" strokeLinecap="round" />
        </g>
      ) : column === 1 ? (
        <g fill="#1677aa">
          {[6, 12, 21, 12, 6, 12, 21, 12, 6].map((h, i) => (
            <rect
              key={i}
              x={2 + i * 5}
              y={24 - h}
              width="3.4"
              height={h}
              rx="1.7"
            />
          ))}
          <text
            x="24"
            y="39"
            fontSize="13"
            fontFamily="Helvetica, sans-serif"
            fontWeight="bold"
            letterSpacing="1"
            textAnchor="middle"
          >
            CISCO
          </text>
        </g>
      ) : (
        <path fill="#1463af" d="M4 7H44V41H31V20H17V41H4Z" />
      )}
    </svg>
  );
}
const vendors = ["Check Point", "Cisco Nexus", "NetApp"];
function Canvas({
  ha,
  first,
  snapshot,
  source,
  stage,
  focus,
  select,
  tick,
  pause,
  live,
  devices,
  inspect,
  go,
  hold,
  notes,
}) {
  const [prefs, setPrefs] = useState({
    previews: true,
    spares: true,
    labels: true,
  });
  const [mode, setMode] = useState("network"),
    [scale, zoom] = useState(1),
    [pan, setPan] = useState([0, 0]);
  const drag = useRef(),
    viewport = useRef();
  function fit() {
    zoom(1);
    setPan([0, 0]);
  }
  function adjust(next) {
    const z = Math.min(2, Math.max(0.6, Math.round(next * 10) / 10));
    zoom(z);
    setPan((p) => p.map((c) => (c * z) / scale));
  }
  function start(e) {
    if (e.target.closest("button,[role=button]") || e.button !== 0) return;
    drag.current = [e.clientX - pan[0], e.clientY - pan[1]];
    e.currentTarget.setPointerCapture(e.pointerId);
  }
  function move(e) {
    if (!drag.current) return;
    const { width, height } = viewport.current.getBoundingClientRect();
    const bound = (n, d) =>
      Math.min(d * 0.62 * scale, Math.max(-d * 0.62 * scale, n));
    setPan([
      bound(e.clientX - drag.current[0], width),
      bound(e.clientY - drag.current[1], height),
    ]);
  }
  const disabled = snapshot.down ? " lost" : "";
  return (
    <div
      data-reporting={live === 4 ? "" : undefined}
      className={"canvas" + (!prefs.labels ? " minimal-labels" : "")}
      style={{
        backgroundPosition: pan.map((n) => n + "px").join(" "),
        backgroundSize: 20 * scale + "px " + 20 * scale + "px",
      }}
    >
      <div className="find-device">
        <Button
          variant="secondary"
          size="sm"
          aria-label="Find a device"
          title="Find a device (Cmd or Ctrl + K)"
          onClick={() => inspect("devices")}
          icon={
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="1.8"
              fill="none"
              aria-hidden="true"
            >
              <circle cx="10" cy="10" r="6.5" />
              <path d="m15 15 6 6" />
            </svg>
          }
        >
          Devices
        </Button>
      </div>
      <MapOptions prefs={prefs} setPrefs={setPrefs} />
      <div className="mode">
        <SegmentedControl
          aria-label="Map view"
          value={mode}
          size="md"
          options={[
            { value: "network", label: "Topology" },
            { value: "routes", label: "Agent routes" },
          ]}
          onChange={(m) => {
            setMode(m);
            fit();
          }}
        />
      </div>
      <div
        ref={viewport}
        className="viewport"
        onPointerDown={start}
        onPointerMove={move}
        onLostPointerCapture={() => (drag.current = null)}
        onDoubleClick={(e) => {
          if (!e.target.closest("button,[role=button]")) fit();
        }}
      >
        <div
          className="world"
          style={{
            transform:
              "translate(" +
              pan[0] +
              "px," +
              pan[1] +
              "px) scale(" +
              scale +
              ")",
          }}
        >
          {mode === "routes" ? (
            <Routes
              ha={ha}
              snapshot={snapshot}
              stage={stage}
              select={select}
              tick={tick}
              live={live}
              pause={pause}
            />
          ) : (
            <DeviceMenu devices={devices} go={go} hold={hold}>
              <div className="diagram">
                <svg
                  className="wires"
                  viewBox="0 0 800 420"
                  preserveAspectRatio="none"
                  fill="none"
                  aria-hidden="true"
                >
                  <path data-link="primary" d="M112 84H400" />
                  <path data-link="cross" d="M112 84C296 84 216 320 400 320" />
                  <path
                    data-link="files-b"
                    className={
                      snapshot.errorsB || snapshot.portDownB ? "fault" : ""
                    }
                    d="M400 320H688"
                  />
                  <path
                    style={{ display: prefs.spares ? undefined : "none" }}
                    className={"spare" + disabled}
                    data-link="backup"
                    d="M112 320H400"
                  />
                  <path
                    style={{ display: prefs.spares ? undefined : "none" }}
                    className={"spare" + disabled}
                    data-link="alternate"
                    d="M112 320C296 320 216 84 400 84"
                  />
                  <path
                    data-link="sync"
                    className={"sync" + disabled}
                    d="M112 84V320"
                  />
                  <path
                    data-link="files-a"
                    className={
                      snapshot.errors || snapshot.portDown ? "fault" : ""
                    }
                    d="M400 84H688"
                  />
                  {!!snapshot.errors && !pause && live === 2 && (
                    <path className="flow" d="M400 84H688" />
                  )}
                </svg>
                <span className={"pair" + disabled}>
                  {snapshot.down ? "Sync lost" : "HA sync"}
                </span>
                {(!!snapshot.errors || snapshot.portDown) && (
                  <button className="faultLabel" onClick={() => select(2, 2)}>
                    {devices[2].facts.port ?? "Port"}
                  </button>
                )}
                {devices.map(({ id, col, i, bad, known, status }) => {
                  const highlighted =
                    focus === i || (focus === null && stage === col + 1);
                  return (
                    <DevicePreview
                      key={id}
                      device={devices[i]}
                      disabled={!prefs.previews}
                    >
                      <button
                        data-equipment={id}
                        style={{
                          left: 14 + col * 36 + "%",
                          top: i % 2 ? "76.19%" : "20%",
                        }}
                        aria-pressed={highlighted}
                        aria-label={id + " · " + vendors[col] + " · " + status}
                        onClick={() => select(col + 1, i)}
                        className={
                          "device d" +
                          col +
                          (bad ? " bad" : known ? "" : " unmeasured") +
                          (highlighted ? " selected" : "")
                        }
                      >
                        <span className="unit">
                          <DeviceMark column={col} />
                          {col > 0 && <i className="jack in" />}
                          {col < 2 && <i className="jack out" />}
                          <span className="health">
                            {bad ? (
                              "!"
                            ) : known ? (
                              <Icon name="check" size={12} />
                            ) : (
                              "?"
                            )}
                          </span>
                        </span>
                        <strong>{id}</strong>
                        <small>
                          {col === 1 && !bad && known
                            ? "Cisco Nexus"
                            : col === 2 && known
                              ? "NetApp · " + status
                              : status}
                        </small>
                      </button>
                    </DevicePreview>
                  );
                })}
                <MapNotes notes={notes} />
              </div>
            </DeviceMenu>
          )}
        </div>
      </div>
      <div className="tools">
        <Control label="Fit view" name="fit" action={fit} />
        <Control
          label="Zoom out"
          name="minus"
          action={() => adjust(scale - 0.2)}
          disabled={scale <= 0.6}
        />
        <button className="percent" onClick={fit} aria-label="Reset zoom">
          {Math.round(scale * 100)}%
        </button>
        <Control
          label="Zoom in"
          name="plus"
          action={() => adjust(scale + 0.2)}
          disabled={scale >= 2}
        />
      </div>
      <div className={"mapnote" + (live == null ? " timestamp" : "")}>
        {live == null ? (
          snapshot.measured ? (
            "+" +
            snapshot.s.t_s +
            " s · " +
            (source === "live" ? "Live data" : "Recorded data")
          ) : (
            "No measurements yet"
          )
        ) : mode === "network" ? (
          <>
            {prefs.spares && (
              <>
                <span />
                Standby link
              </>
            )}
          </>
        ) : tick >= 4 ? (
          "Recheck · " + (first ?? "SW-01")
        ) : (
          "Evidence routes"
        )}
      </div>
    </div>
  );
}
export default function Tour({
  incident,
  investigation,
  callStage,
  onGreeted,
  library,
  report,
  telemetry,
  topology,
}) {
  // What stands out comes from the measurements, never from the incident's label.
  const first = suspect(telemetry);
  const ha = telemetry.gateway["CP-02"] === "down",
    server = first === "SRV-01";
  const chat = useAskAtlas();
  const startRun = useStartRun();
  const nextRun = useRunNextCheck();
  const [follow, setFollow] = useState(false),
    [stage, setStage] = useState(0),
    [focus, setFocus] = useState(null),
    [completedAfter, setCompletedAfter] = useState(0),
    [tasks, check] = useState(
      reportSteps.map((label, i) => ({ id: String(i), label })),
    );
  const thread = useThread(incident.id);
  const { messages, draft, asking, pending } = thread;
  const patch = (change) => patchThread(incident.id, change);
  const edit = (text) => patch(() => ({ draft: text }));
  // The side panel: "report", "knowledge" or closed. `shown` lags while it closes.
  // A finished investigation opens with its report, unless it was closed.
  const opensReport = (id) =>
    !!id &&
    matchMedia("(min-width: 741px)").matches &&
    readThread(incident.id).closedReport !== id;
  const [sheet, setSheet] = useState(() =>
      !callStage &&
      investigation.state === "completed" &&
      opensReport(investigation.run?.id)
        ? "report"
        : null,
    ),
    [shown, setShown] = useState(sheet),
    [asked, setAsked] = useState(false);
  // What was already there when the chat opened does not enter again.
  const [openedOn] = useState(
    () =>
      !callStage &&
      investigation.state === "completed" &&
      investigation.run?.id,
  );
  const opener = useRef(null);
  const tools = useRef(null);
  // Opening a chat only fades its conversation in. The map, the report and the
  // controls skip their entrance. A chat that Atlas is bringing in keeps it.
  const screen = useRef(null);
  useLayoutEffect(() => {
    if (callStage) return;
    const settle = () => {
      for (const a of screen.current?.getAnimations({ subtree: true }) ?? [])
        if (
          a.effect.getComputedTiming().endTime !== Infinity &&
          !a.effect.target?.matches(".thread")
        )
          a.finish();
    };
    settle();
    const frame = requestAnimationFrame(settle);
    return () => cancelAnimationFrame(frame);
  }, []);
  // The Library opens on top of the workspace, so the run and chat continue.
  const leaveLibrary = () => {
    location.hash = links.incident(incident.id);
  };
  const [sample, changeSample] = useState("1");
  const snapshot = sampleAt(telemetry, sheet === "snapshot" ? sample : "1");
  // The suggestion follows the measurements until the person edits the handoff.
  const [edited, setEdited] = useState(null);
  const suggested = {
    owner: ownerOf(first),
    tags: first ? [first] : [],
    note: "",
  };
  const handoff = edited ?? suggested;
  const setHandoff = (next) => setEdited((old) => next(old ?? suggested));
  const composer = useRef();
  const scroll = useRef();
  // Live events drive the screen. The recording plays only when asked to.
  const { state, checks, step, run } = investigation;
  const [replayed, setReplayed] = useState(null);
  const running = state === "running";
  // Atlas is still taking the call. The run shows once it has greeted.
  const held = !!callStage;
  const replaying = !running && !!run && replayed === run.id;
  const completed = replaying || state === "completed";
  const idle = !replaying && !held && state === "idle";
  const failed = !replaying && state === "failed";
  const plan = replaying
    ? investigationPlan(telemetry)
    : checks
        .filter((c) => c.done)
        .map((c) => ({
          stage: c.step,
          label: labels[c.step],
          finding: c.title,
          detail: c.detail ?? "",
        }));
  const phase = replaying
    ? null
    : running || failed
      ? livePhase(step)
      : LAST_PHASE;
  const {
    tick,
    clock,
    paused: pause,
    done: end,
    toggle,
    play,
    restart,
  } = useReplay(phase, failed || held);
  const runState = held
    ? "active"
    : idle
      ? "idle"
      : end
        ? "done"
        : pause
          ? "paused"
          : "active";
  const steps = report.findings.map((f) => [
      f.title,
      f.text,
      f.tool,
      f.result,
      f.question,
      f.answer,
    ]),
    live = replaying ? plan[tick]?.stage : running && !held ? step : undefined,
    devices = makeNodes(snapshot, topology);
  const device = devices[focus],
    // Empty until a report exists. Nothing is shown in place of a missing finding.
    current = steps[stage],
    context = device?.id || labels[stage];
  const explanation =
    focus === 3 && first === "SW-01" && snapshot.errorsB === 0
      ? "No new CRC errors." +
        (snapshot.s.probe_b_ms == null
          ? ""
          : " Writes stayed at " + snapshot.s.probe_b_ms + " ms.")
      : focus === 0 && ha && snapshot.s["CP-01"] === "active"
        ? "Active. There is no standby while CP-02 is down."
        : current?.[1];
  const suggestion =
    focus === 3 && first === "SW-01" ? "How does SW-01 compare?" : current?.[4];
  const title = incident.title;
  // A finding stays hidden until the run has reached it. The summary waits for all.
  const reached = (i) =>
    completed || checks.some((c) => c.step === i && c.done);
  const known = !!current && (stage === 0 ? completed : reached(stage));
  const {
    glide,
    follow: keepUp,
    stop: stopScroll,
  } = useAutoScroll(
    scroll,
    running || asking || !!pending || messages.some((m) => m.fresh),
  );
  function select(i, node = null, auto = false) {
    if (!auto) setFollow(false);
    setFocus(node);
    setStage(i);
    // Picking something on the map leaves the panel that was covering it.
    if (!auto) setSheet((old) => (!lasting(old) ? null : old));
    if (scroll.current && !auto) {
      stopScroll();
      scroll.current.scrollTop = 0;
    }
  }
  useEffect(() => {
    if (follow && live != null) select(live, null, true);
  }, [live, follow]);
  const opened = useRef(false);
  useEffect(() => {
    const first = !opened.current;
    opened.current = true;
    // A run that ended before this chat was opened stays above the conversation.
    if (end && first) return;
    if (!end) {
      setCompletedAfter(0);
      return;
    }
    // Keep the result in chronological order, after the current exchange.
    setCompletedAfter(messages.length + (pending ? 1 : 0));
    if (messages.length) keepUp();
  }, [end]);
  useEffect(() => {
    if (!messages.length) return;
    // A question always brings the chat down. An answer follows the reader.
    if (messages.at(-1).q) glide("end");
    else keepUp();
  }, [messages]);
  const started = useRef(false);
  useEffect(() => {
    if (running) glide("end");
    // The finished run folds into a summary. Show it from its first line.
    else if (started.current && !messages.length) glide("start");
    started.current = running;
  }, [running]);
  function playback() {
    if (end) {
      glide("start");
    }
    if (replaying) return toggle();
    restart();
    setReplayed(run.id);
  }
  function openSheet(panel) {
    if (sheet !== panel) opener.current = document.activeElement;
    setAsked(true);
    setShown(panel);
    setSheet(panel);
  }
  function closeSheet() {
    // The handoff is edited from the report, so closing it goes back there.
    if (sheet === "notes" && completed) {
      setShown("report");
      setSheet("report");
      return;
    }
    if (sheet === "report") patch(() => ({ closedReport: run?.id }));
    setSheet(null);
    const back = opener.current ?? tools.current?.querySelector("button");
    back?.focus?.({ preventScroll: true });
  }
  // The map belongs to a live run. Its report opens when Atlas is back.
  const watched = useRef(false);
  const sheetNow = useRef(sheet);
  useEffect(() => {
    sheetNow.current = sheet;
  }, [sheet]);
  useEffect(() => {
    if (running) {
      watched.current = true;
      setSheet((old) => (old === "report" ? null : old));
      return;
    }
    if (!watched.current || state !== "completed") return;
    watched.current = false;
    const id = setTimeout(() => {
      // The reader may be looking at what Atlas used. That stays open.
      if (sheetNow.current || !opensReport(run.id)) return;
      opener.current = null;
      setAsked(false);
      setShown("report");
      setSheet("report");
    }, REPORT_DELAY_MS);
    return () => clearTimeout(id);
  }, [running, state]);
  useEffect(() => {
    if (sheet) return;
    const id = setTimeout(() => setShown(null), 360);
    return () => clearTimeout(id);
  }, [sheet]);
  function inspect(type, at = "1") {
    if (location.hash === links.incidentLibrary(incident.id)) leaveLibrary();
    if (type === "snapshot") changeSample(at);
    setFollow(false);
    openSheet(type);
  }
  useEffect(() => {
    const shortcut = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inspect("devices");
      }
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  function go(d, type) {
    select(d.col + 1, d.i);
    if (type === "chat") {
      requestAnimationFrame(() => composer.current?.focus());
      return;
    }
    if (type === "notes")
      setHandoff((old) => ({
        ...old,
        tags: [...new Set([...old.tags, d.id])],
      }));
    inspect(type);
  }
  function ask(q) {
    q = q.trim();
    if (!q || pending || asking) return;
    setFollow(false);
    sendQuestion(
      incident.id,
      q,
      context,
      chat.mutateAsync({
        incident_id: incident.id,
        question: q,
        context,
        at_s: sheet === "snapshot" ? snapshot.s.t_s : null,
      }),
    );
  }
  // The one thing to do next. Its result arrives in the chat like any answer.
  const nextCheck = report.next_check;
  const checked = !!nextCheck && wasAsked(messages, nextCheck.label);
  function runNext() {
    if (pending || asking) return;
    setFollow(false);
    sendQuestion(
      incident.id,
      nextCheck.label,
      "Next check",
      nextRun.mutateAsync(incident.id),
    );
  }
  function save() {
    const text = [
      title,
      incident.datacenter_id + " • Lab incident review",
      ...steps.map(
        (s) => s[0] + "\n" + s[1] + "\n" + s[2] + " " + JSON.stringify(s[3]),
      ),
      "Next check: " +
        (nextCheck
          ? nextCheck.label + (checked ? " (done)" : " (not run)")
          : "None"),
      "Shift handoff",
      "Next owner: " + (handoff.owner.trim() || "Unassigned"),
      "Tags: " + (handoff.tags.join(", ") || "None"),
      handoff.note.trim() || "No handoff note",
      ...tasks.map((t) => (t.done ? "[x] " : "[ ] ") + t.label),
      report.recovery,
      "Cause unconfirmed. No changes made by the agent.",
    ].join("\n\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    a.download = incident.id + "-review.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  // The run is in the chat only while there is something to follow or to do.
  // Its finished checks are listed under Knowledge.
  const progress = held ? null : replaying ? (
    !end && (
      <Activity plan={plan} tick={tick} paused={pause} toggle={playback} />
    )
  ) : state === "completed" ? null : (
    <LiveRun
      investigation={investigation}
      start={() => startRun.mutate(incident.id)}
      starting={startRun.isPending}
    />
  );
  // The only artifact in the chat. Everything else is text or a link.
  const reportCard = !held && completed && end && (
    <ReportCard
      findings={steps.length}
      open={sheet === "report"}
      still={!replaying && openedOn === run?.id}
      onOpen={() => inspect("report")}
    />
  );
  // Everything behind what the chat says: each finished check and each answer.
  const used = collectUsed([
    ...steps.flatMap((s, i) =>
      reached(i) ? [{ title: s[2], result: s[3], use: s[0] }] : [],
    ),
    ...messages.flatMap((m, i) =>
      m.q === undefined
        ? m.sources.map((s) => ({ ...s, use: messages[i - 1]?.q ?? "Chat" }))
        : [],
    ),
  ]);
  const inHistory =
    end && completedAfter > 0 && messages.length >= completedAfter;
  // Every conclusion Atlas has reached so far, pinned on the map. A finding
  // that names no device sits on the first device of the layer it checked.
  const home = { 1: 0, 2: 2, 3: 4 };
  const notes = [
    ...plan.slice(0, end || !replaying ? plan.length : tick).flatMap((p, k) => {
      if (p.stage === 4) return [];
      const text = p.finding + " " + (p.detail ?? "");
      const named = devices.filter((d) => text.includes(d.id));
      const d = named.find((d) => d.bad) ?? named[0];
      const issue =
        p.issue ??
        (/down|errors|waiting|slowed|lost|unavailable/i.test(p.finding) &&
          !/^(no |both switch|switches were)/i.test(p.finding));
      return [
        {
          key: [replaying ? "replay" : run?.id, "check", k].join("-"),
          anchor: d ? d.i : (home[p.stage] ?? "path"),
          open: /not (measured|checked)/i.test(p.finding),
          bad: d && p.stage > 0 ? d.bad && issue : issue,
          text: p.finding,
          origin: p.label,
          pick: d ? () => select(d.col + 1, d.i) : () => select(p.stage),
        },
      ];
    }),
    ...messages.flatMap((m, k) => {
      const d = m.ans && devices.find((d) => d.id === m.context);
      return d
        ? [
            {
              key: "chat-" + k,
              anchor: d.i,
              bad: d.bad,
              text: m.ans,
              origin: "From your chat",
              pick: () => select(d.col + 1, d.i),
            },
          ]
        : [];
    }),
  ];
  const status = held
    ? "Taking the call"
    : idle
      ? "Ready"
      : failed
        ? "Stopped"
        : running
          ? "Investigating · " + (step + 1) + " of " + CHECKS
          : end
            ? "Complete"
            : (pause ? "Paused" : "Replaying") +
              " · " +
              (tick + 1) +
              " of " +
              plan.length;
  return (
    <>
      {library && <KnowledgePanel id={incident.id} onBack={leaveLibrary} />}
      <main
        ref={screen}
        data-incident={incident.id}
        data-sheet={sheet ? "" : undefined}
        inert={library}
      >
        <section className="work" aria-label="Investigation map">
          <Canvas
            {...{
              ha,
              first,
              snapshot,
              source: telemetry.mode,
              stage,
              focus,
              select,
              pause,
              live,
              devices,
              inspect,
              go,
            }}
            tick={replaying ? tick : 0}
            notes={notes}
            hold={() => setFollow(false)}
          />
          <div className="playbar">
            <Control
              name={end ? "replay" : pause ? "play" : "pause"}
              label={
                running ? "Live" : end ? "Replay" : pause ? "Resume" : "Pause"
              }
              disabled={running || !run}
              action={playback}
            />
            <div className="rail">
              {labels.map((name, i) => (
                <button
                  key={name}
                  data-rail={i}
                  className={
                    (stage === i ? "here " : "") + (live === i ? "now" : "")
                  }
                  onClick={() => select(i)}
                  aria-current={stage === i ? "step" : undefined}
                >
                  <i />
                  {name}
                </button>
              ))}
            </div>
            <button
              className="follow"
              aria-pressed={follow}
              disabled={!run}
              onClick={() => {
                if (!follow && !running) {
                  if (replaying) play();
                  else playback();
                }
                setFollow(!follow);
              }}
            >
              <Icon name="target" />
              {follow ? "Following" : "Follow"}
            </button>
          </div>
        </section>
        <SidePanel
          title={panels[shown] ?? "Report"}
          open={Boolean(sheet)}
          focus={asked}
          onClose={closeSheet}
        >
          {shown === "sources" ? (
            <SourcePanel id={incident.id} />
          ) : shown === "devices" ? (
            <Explorer
              devices={devices}
              selected={device}
              onPick={(d) => select(d.col + 1, d.i)}
            />
          ) : shown === "snapshot" ? (
            <Samples ha={ha} snapshot={snapshot} change={changeSample} />
          ) : shown === "notes" ? (
            <Notes handoff={handoff} update={setHandoff} save={save} />
          ) : shown === "knowledge" ? (
            <UsedKnowledge
              used={used}
              onLibrary={() => {
                setSheet(null);
                location.hash = links.incidentLibrary(incident.id);
              }}
            />
          ) : shown && !(completed && steps.length) ? (
            <EmptyState
              bare
              icon={<Icon name="report" size={20} />}
              title={running ? "Not ready yet" : "No report yet"}
            />
          ) : shown ? (
            <div className="detail report-view">
              <div className="report-hero">
                <span className="eyebrow">
                  {incident.id} · {incident.datacenter_id} ·{" "}
                  {incident.severity === "critical" ? "Critical" : "Warning"} ·{" "}
                  {ago(incident.opened_at)}
                </span>
                <h2>{title}</h2>
                <div className="report-flags">
                  <span>Cause unconfirmed</span>
                  <span>No configuration changes</span>
                </div>
              </div>
              <p>{steps.at(-1)[1]}</p>
              <p className="report-recovery">{report.recovery}</p>
              {nextCheck && (
                <p className="report-chosen">
                  Next check · {nextCheck.label} ·{" "}
                  {checked ? "Done" : "Not run"}
                </p>
              )}
              <ProgressTracker
                title="Review checklist"
                steps={tasks}
                onChange={check}
              />
              <div className="handoff-box">
                <Separator label="Shift handoff" />
                <div className="brief-row">
                  <b>{handoff.owner.trim() || "Unassigned"}</b>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => inspect("notes")}
                  >
                    Edit handoff
                  </Button>
                </div>
                <div className="tokens">
                  {handoff.tags.map((tag) => (
                    <Badge key={tag}>{tag}</Badge>
                  ))}
                </div>
                {handoff.note && <p dir="auto">{handoff.note}</p>}
                <Button
                  variant="secondary"
                  icon={<Icon name="download" />}
                  onClick={save}
                >
                  Download report
                </Button>
              </div>
            </div>
          ) : null}
        </SidePanel>
        <aside aria-label="Incident chat">
          <div className="agent">
            <AtlasFlight
              telemetry={telemetry}
              clock={clock}
              phase={phase}
              paused={pause}
              done={end}
              live={running}
              ha={ha}
              chatAction={
                pending || asking ? "think" : draft ? "input" : "idle"
              }
            />
            <div>
              <strong>Atlas</strong>
              <button
                className={"status " + runState}
                aria-live="polite"
                onClick={() => inspect("knowledge")}
                title="Show what Atlas checked"
              >
                <i aria-hidden="true">
                  {idle || held ? "" : end ? "✓" : pause ? "Ⅱ" : ""}
                </i>
                {status}
              </button>
            </div>
            <span className="spacer" />
            <Options
              inspect={inspect}
              hold={() => setFollow(false)}
              again={
                state === "completed" && !startRun.isPending
                  ? () => startRun.mutate(incident.id)
                  : undefined
              }
            />
          </div>
          <nav ref={tools} className="chat-tools" aria-label="Incident tools">
            <Button
              variant="ghost"
              size="sm"
              aria-label="Incident report"
              aria-expanded={sheet === "report"}
              icon={<Icon name="report" />}
              onClick={() =>
                sheet === "report" ? closeSheet() : inspect("report")
              }
            >
              Report
            </Button>
            <Button
              variant="ghost"
              size="sm"
              aria-label="Knowledge"
              aria-expanded={sheet === "knowledge"}
              icon={<Icon name="link" />}
              onClick={() =>
                sheet === "knowledge" ? closeSheet() : inspect("knowledge")
              }
            >
              Knowledge
            </Button>
          </nav>
          <div className="thread" ref={scroll}>
            <CallIntro
              incident={incident}
              stage={callStage}
              onGreeted={onGreeted}
            />
            {startRun.error && <p role="alert">{startRun.error.message}</p>}
            {!known ? (
              !follow &&
              stage > 0 && (
                <section className="guide" key={context}>
                  <h2>
                    {device ? device.id + " · " + device.status : labels[stage]}
                  </h2>
                  <p>Not checked yet.</p>
                </section>
              )
            ) : (
              <section className="guide" key={context}>
                {(device || stage > 0) && (
                  <div className="eyebrow">
                    {device ? vendors[device.col] : labels[stage]}
                  </div>
                )}
                <h2>
                  {device ? device.id + " · " + device.status : current[0]}
                </h2>
                <p>{explanation}</p>
                {stage === 0 && first && (
                  <p>
                    Check{" "}
                    <button
                      className="mention"
                      onClick={() =>
                        server
                          ? inspect("sources")
                          : select(
                              first.startsWith("CP") ? 1 : 2,
                              devices.find((d) => d.id === first).i,
                            )
                      }
                    >
                      {first}
                    </button>{" "}
                    first.
                  </p>
                )}
                <p className="chat-links">
                  <button
                    className="mention"
                    onClick={() => inspect("knowledge")}
                  >
                    Evidence
                  </button>
                  {stage === 0 && (
                    <button
                      className="mention"
                      onClick={() => inspect("snapshot")}
                    >
                      Samples
                    </button>
                  )}
                </p>
              </section>
            )}
            {!inHistory && reportCard}
            <Conversation
              id={incident.id}
              thread={thread}
              onSources={() => inspect("knowledge")}
              after={(i) => inHistory && completedAfter === i + 1 && reportCard}
            />
            {progress}
          </div>
          <div className="composer">
            {!pending && known && (
              <div className="suggestions">
                {nextCheck && completed && end && !checked && !asking && (
                  <Button
                    variant="primary"
                    size="sm"
                    className="next-check"
                    icon={<Icon name="right" size={14} />}
                    onClick={runNext}
                  >
                    {nextCheck.label}
                  </Button>
                )}
                {[
                  suggestion,
                  stage === 4 ? "What happened before?" : steps.at(-1)[4],
                ]
                  .filter((q) => q && !messages.some((m) => m.q === q))
                  .map((q) => (
                    <button className="question" key={q} onClick={() => ask(q)}>
                      <Icon name="reply" size={14} />
                      {q}
                    </button>
                  ))}
              </div>
            )}
            <Composer
              draft={draft}
              onDraft={edit}
              onSend={() => ask(draft)}
              busy={!!pending || asking}
              placeholder={device ? "Ask about " + context : "Ask Atlas"}
              onFocus={() => setFollow(false)}
              inputRef={composer}
            >
              <Icon name="link" size={15} />
              {device ? device.id : stage === 0 ? incident.id : context}
              {!!stage && (
                <button
                  type="button"
                  aria-label="Clear context"
                  onClick={() => select(0)}
                >
                  <Icon name="cross" size={13} />
                </button>
              )}
            </Composer>
          </div>
        </aside>
      </main>
    </>
  );
}
