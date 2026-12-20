import { links } from "@/lib/route";
import { AppBar } from "../datacenters/AppBar";
import { LiveRun } from "../incidents/LiveRun";
import { useStartRun } from "../incidents/mutations";
import { CHECKS } from "../incidents/live";
import { LAST_PHASE, livePhase } from "./replay";
import { RunIndicator } from "../incidents/RunIndicator";
import { useAskAtlas } from "../agent/mutations";
import { KnowledgePanel } from "../knowledge/KnowledgePanel";
import { RunPanel } from "../incidents/RunPanel";
import { SourcePanel } from "../integrations/SourcePanel";
import { useEffect, useRef, useState } from "react";
import {
  DeviceMenu,
  DevicePreview,
  Options,
  MapOptions,
  Explorer,
  Samples,
  sampleAt,
  Notes,
  panels,
} from "./investigation";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Separator } from "@/components/ui/separator";
import { Routes } from "./routes";
import { useAutoScroll } from "./autoscroll";
import { AtlasFlight } from "./flight";
import { SidePanel, MapNotes } from "./SidePanel";
import { TypedAnswer } from "./TypedAnswer";

import {
  Activity,
  ReplyProgress,
  investigationPlan,
  useReplay,
} from "./activity";
import { ToolCallCard } from "@/components/ui/tool";
import { ProgressTracker } from "@/components/ui/progress";
import { MessageActions } from "@/components/ui/message-actions";
import { SegmentedControl } from "@/components/ui/segmented-control";

import { Tooltip } from "@/components/ui/tooltip";

import { SmartRecommendation } from "@/components/ui/smart-recommendation";

const labels = ["Impact", "Gateways", "Switches", "Storage", "Decision"];
const reportSteps = [
  "Review both gateway states",
  "Check interface counters",
  "Confirm service recovery",
];
const options = (ha) =>
  ha
    ? [
        [
          "Check the standby member",
          "CP-02 is down while CP-01 still forwards traffic.",
        ],
        [
          "Review the sync link",
          "Sync is unavailable. Its cause is still unknown.",
        ],
      ]
    : [
        [
          "Inspect both ends of Eth1/7",
          "The CRC increase predates the latency spike.",
        ],
        [
          "Review the optical readings",
          "No transceiver measurements are available yet.",
        ],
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
const ids = ["CP-01", "CP-02", "SW-01", "SW-02", "NA-01", "NA-02"];
const layer = (i) => Math.floor(i / 2) + 1;
function makeNodes({ down, errors }, topology) {
  const statuses = [
    "Active",
    down ? "Down" : "Standby",
    errors ? "+" + errors + " CRC" : "Healthy",
    "Healthy",
    "3 ms",
    "3 ms",
  ];
  return ids.map((id, i) => ({
    id,
    facts: topology.devices.find((d) => d.id === id)?.facts ?? {},
    i,
    col: layer(i) - 1,
    bad: (down && i === 1) || (i === 2 && errors > 0),
    crc: i === 2 ? errors : errors === null ? null : 0,
    status: statuses[i],
  }));
}
function Canvas({
  ha,
  snapshot,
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
      <button
        className="find-device"
        aria-label="Find a device"
        title="Find a device (Cmd or Ctrl + K)"
        onClick={() => inspect("devices")}
      >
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
        <span>Devices</span>
      </button>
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
                  <path data-link="files-b" d="M400 320H688" />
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
                    className={snapshot.errors ? "fault" : ""}
                    d="M400 84H688"
                  />
                  {!!snapshot.errors && !pause && live === 2 && (
                    <path className="flow" d="M400 84H688" />
                  )}
                </svg>
                <span className={"pair" + disabled}>
                  {snapshot.down ? "Sync lost" : "HA sync"}
                </span>
                {!!snapshot.errors && (
                  <button className="faultLabel" onClick={() => select(2, 2)}>
                    Eth1/7
                  </button>
                )}
                {devices.map(({ id, col, i, bad, status }) => {
                  const highlighted =
                    focus === i || (focus === null && stage === col + 1);
                  return (
                    <DevicePreview
                      key={id}
                      device={devices[i]}
                      ha={snapshot.down}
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
                          (bad ? " bad" : "") +
                          (highlighted ? " selected" : "")
                        }
                      >
                        <span className="unit">
                          <DeviceMark column={col} />
                          {col > 0 && <i className="jack in" />}
                          {col < 2 && <i className="jack out" />}
                          <span className="health">
                            {bad ? "!" : <Icon name="check" size={12} />}
                          </span>
                        </span>
                        <strong>{id}</strong>
                        <small>
                          {col === 1 && !bad
                            ? "Cisco Nexus"
                            : col === 2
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
          "+" + snapshot.s.t_s + " s"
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
          "Recheck · " + (snapshot.server ? "SRV-01" : ha ? "CP-02" : "SW-01")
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
  library,
  report,
  telemetry,
  topology,
}) {
  const ha = incident.scenario === "ha",
    server = incident.scenario === "server";
  const chat = useAskAtlas();
  const startRun = useStartRun();
  const [follow, setFollow] = useState(false),
    [stage, setStage] = useState(0),
    [focus, setFocus] = useState(null),
    [expanded, expand] = useState(false),
    [completedAfter, setCompletedAfter] = useState(0),
    [messages, update] = useState([]),
    [draft, edit] = useState(""),
    [pending, wait] = useState(null),
    [chosen, choose] = useState(null),
    [tasks, check] = useState(
      reportSteps.map((label, i) => ({ id: String(i), label })),
    ),
    [detail, show] = useState(null);
  // The side panel: which tab is open, and which one stays rendered while it closes.
  const [sheet, setSheet] = useState(null),
    [shown, setShown] = useState(null);
  const opener = useRef(null);
  // The Library opens on top of the workspace, so the run and chat continue.
  const leaveLibrary = () => {
    location.hash = links.incident(incident.id);
  };
  const [sample, changeSample] = useState("1");
  const snapshot = sampleAt(
    ha,
    detail === "snapshot" ? sample : "1",
    telemetry,
    server,
  );
  const [handoff, setHandoff] = useState({
    owner: server ? "Server team" : ha ? "NOC" : "Network team",
    tags: [server ? "SRV-01" : ha ? "CP-02" : "SW-01"],
    note: "",
  });
  const composer = useRef();
  const scroll = useRef();
  // Live events drive the screen. The recording plays only when asked to.
  const { state, checks, step, run } = investigation;
  const [replayed, setReplayed] = useState(null);
  const running = state === "running";
  const replaying = !running && !!run && replayed === run.id;
  const completed = replaying || state === "completed";
  const idle = !replaying && state === "idle";
  const failed = !replaying && state === "failed";
  const plan = replaying
    ? investigationPlan(ha, server)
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
    seconds,
    clock,
    paused: pause,
    done: end,
    toggle,
    play,
    restart,
  } = useReplay(phase, failed);
  const runState = idle ? "idle" : end ? "done" : pause ? "paused" : "active";
  const steps = report.findings.map((f) => [
      f.title,
      f.text,
      f.tool,
      f.result,
      f.question,
      f.answer,
    ]),
    live = replaying ? plan[tick]?.stage : running ? step : undefined,
    devices = makeNodes(snapshot, topology);
  const device = devices[focus],
    current = steps[stage],
    context = device?.id || labels[stage];
  const explanation =
    focus === 3 && !ha && !server
      ? "No new CRC errors. Writes stayed at 5 ms."
      : focus === 0 && ha
        ? "Active. There is no standby while CP-02 is down."
        : current[1];
  const suggestion =
    focus === 3 && !ha && !server ? "How does SW-01 compare?" : current[4];
  const title = incident.title;
  // A finding stays hidden until the run has reached it. The summary waits for all.
  const reached = (i) =>
    completed || checks.some((c) => c.step === i && c.done);
  const known = stage === 0 ? completed : reached(stage);
  const {
    glide,
    follow: keepUp,
    stop: stopScroll,
  } = useAutoScroll(
    scroll,
    !detail &&
      (running || chat.isPending || !!pending || messages.some((m) => m.fresh)),
  );
  function select(i, node = null, auto = false) {
    if (!auto) setFollow(false);
    setFocus(node);
    setStage(i);
    show(null);
    if (scroll.current && !auto) {
      stopScroll();
      scroll.current.scrollTop = 0;
    }
  }
  useEffect(() => {
    if (follow && live != null) select(live, null, true);
  }, [live, follow]);
  useEffect(() => {
    if (!end) {
      expand(false);
      setCompletedAfter(0);
      return;
    }
    // Keep the result in chronological order, after the current exchange.
    setCompletedAfter(messages.length + (pending ? 1 : 0));
    if (!detail && messages.length) keepUp();
  }, [end]);
  useEffect(() => {
    if (detail || !messages.length) return;
    // A question always brings the chat down. An answer follows the reader.
    if (messages.at(-1).q) glide("end");
    else keepUp();
  }, [messages]);
  const started = useRef(false);
  useEffect(() => {
    if (running && !detail) glide("end");
    // The finished run folds into a summary. Show it from its first line.
    else if (started.current && !detail && !messages.length) glide("start");
    started.current = running;
  }, [running]);
  function openProgress() {
    setFollow(false);
    show(null);
    expand(true);
    requestAnimationFrame(() =>
      document.getElementById("activity")?.scrollIntoView({ block: "start" }),
    );
  }
  function playback() {
    if (end) {
      expand(false);
      show(null);
      glide("start");
    }
    if (replaying) return toggle();
    restart();
    setReplayed(run.id);
  }
  function openSheet(tab) {
    if (!sheet) opener.current = document.activeElement;
    setShown(tab);
    setSheet(tab);
  }
  function closeSheet() {
    setSheet(null);
    opener.current?.focus?.({ preventScroll: true });
  }
  useEffect(() => {
    if (sheet) return;
    const id = setTimeout(() => setShown(null), 360);
    return () => clearTimeout(id);
  }, [sheet]);
  function inspect(type, at = "1") {
    if (type === "knowledge") {
      setSheet(null);
      location.hash = links.incidentLibrary(incident.id);
      return;
    }
    if (location.hash === links.incidentLibrary(incident.id)) leaveLibrary();
    if (type === "runs" || type === "report") return openSheet(type);
    if (type === "snapshot") changeSample(at);
    setFollow(false);
    show(type);
    scroll.current.scrollTop = 0;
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
    if (!q || pending || chat.isPending) return;
    setFollow(false);
    show(null);
    edit("");
    update((old) => [...old, { q, context }]);
    chat.mutate(
      {
        incident_id: incident.id,
        question: q,
        context,
        at_s: detail === "snapshot" ? snapshot.s.t_s : null,
      },
      {
        onSuccess: (answer) => wait({ ...answer, context }),
        onError: (err) =>
          update((old) => [...old, { ans: err.message, sources: [], context }]),
      },
    );
  }
  function finishReply() {
    wait(null);
    update((old) => [...old, { ...pending, fresh: true }]);
  }
  function save() {
    const text = [
      title,
      incident.datacenter_id + " • Simulated incident review",
      ...steps.map(
        (s) => s[0] + "\n" + s[1] + "\n" + s[2] + " " + JSON.stringify(s[3]),
      ),
      "Selected check: " + (chosen || "None"),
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
  const activity = detail ? null : !replaying ? (
    <LiveRun
      investigation={investigation}
      expanded={expanded}
      expand={expand}
      start={() => startRun.mutate(incident.id)}
      starting={startRun.isPending}
      error={startRun.error?.message}
    />
  ) : (
    <Activity
      plan={plan}
      tick={tick}
      seconds={seconds}
      paused={pause}
      select={select}
      report={() => inspect("report")}
      recovery={() => inspect("snapshot", "2")}
      toggle={playback}
      expanded={expanded}
      expand={expand}
    />
  );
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
        /down|errors|waiting|240 ms|slowed|lost|unavailable/i.test(p.finding) &&
        !/^no /i.test(p.finding);
      return [
        {
          key: "check-" + k,
          anchor: d ? d.i : (home[p.stage] ?? "path"),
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
  const status = idle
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
      <AppBar>
        <a href={links.datacenter(incident.datacenter_id)}>
          {incident.datacenter_id}
        </a>
        <Icon name="right" size={13} />
        <span className={"severity " + (ha ? "warn" : "")} />
        <span aria-current="page">{title}</span>
      </AppBar>
      {library && <KnowledgePanel id={incident.id} onBack={leaveLibrary} />}
      <main data-sheet={sheet ? "" : undefined} inert={library}>
        <section className="work" aria-label="Investigation map">
          <Canvas
            {...{
              ha,
              snapshot,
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
          open={Boolean(sheet)}
          tab={shown}
          onTab={openSheet}
          onClose={closeSheet}
        >
          {shown === "runs" ? (
            <RunPanel id={incident.id} />
          ) : shown === "report" && !completed ? (
            <EmptyState
              bare
              icon={<Icon name="report" size={20} />}
              title={running ? "Not ready yet" : "No report yet"}
            />
          ) : shown === "report" ? (
            <div className="detail report-view">
              <div className="report-hero">
                <span className="eyebrow">{incident.id}</span>
                <h2>{title}</h2>
                <div className="report-flags">
                  <span>Cause unconfirmed</span>
                  <span>No configuration changes</span>
                </div>
              </div>
              <p>{steps[4][1]}</p>
              <p className="report-recovery">{report.recovery}</p>
              {chosen && (
                <p className="report-chosen">Selected check · {chosen}</p>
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
                  variant="primary"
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
              server={server}
              clock={clock}
              phase={phase}
              paused={pause}
              done={end}
              live={running}
              ha={ha}
              chatAction={
                pending || chat.isPending ? "think" : draft ? "input" : "idle"
              }
            />
            <div>
              <strong>Atlas</strong>
              <button
                className={"status " + runState}
                aria-live="polite"
                aria-controls={detail ? undefined : "activity"}
                onClick={openProgress}
                title="Show investigation activity"
              >
                <i aria-hidden="true">
                  {idle ? "" : end ? "✓" : pause ? "Ⅱ" : ""}
                </i>
                {status}
              </button>
            </div>
            <span className="spacer" />
            <Control
              label="Recorded checks"
              name="list"
              action={() => inspect(detail === "checks" ? null : "checks")}
            />
            <Options inspect={inspect} hold={() => setFollow(false)} />
          </div>
          <nav className="chat-tools" aria-label="Incident tools">
            <Button
              variant="ghost"
              size="sm"
              aria-label="Incident report"
              aria-expanded={sheet === "report"}
              icon={<Icon name="report" />}
              onClick={() => inspect("report")}
            >
              Report
            </Button>
            <span className="with-indicator">
              <Button
                variant="ghost"
                size="sm"
                aria-label="Investigations"
                aria-expanded={sheet === "runs"}
                icon={<Icon name="list" />}
                onClick={() => inspect("runs")}
              >
                Runs
              </Button>
              <RunIndicator id={incident.id} open={sheet === "runs"} />
            </span>
            <Button
              variant="ghost"
              size="sm"
              aria-label="Knowledge"
              icon={<Icon name="link" />}
              onClick={() => inspect("knowledge")}
            >
              Knowledge
            </Button>
          </nav>
          <div className="thread" ref={scroll}>
            {!inHistory && activity}
            {detail ? (
              <section className="detail">
                <div className="detailtop">
                  <b>{panels[detail]}</b>
                  <Control
                    name="cross"
                    label="Back to conversation"
                    action={() => inspect(null)}
                  />
                </div>
                {detail === "sources" ? (
                  <SourcePanel id={incident.id} />
                ) : detail === "devices" ? (
                  <Explorer
                    devices={devices}
                    selected={device}
                    onPick={(d) => select(d.col + 1, d.i)}
                  />
                ) : detail === "snapshot" ? (
                  <Samples ha={ha} snapshot={snapshot} change={changeSample} />
                ) : detail === "notes" ? (
                  <Notes handoff={handoff} update={setHandoff} save={save} />
                ) : (
                  <>
                    {!steps.some((_, i) => reached(i)) && <p>No checks yet.</p>}
                    {steps.map(
                      (s, i) =>
                        reached(i) && (
                          <div className="check" key={i}>
                            <ToolCallCard
                              name={s[2]}
                              result={s[3]}
                              defaultOpen={i === stage}
                              status="success"
                            />
                          </div>
                        ),
                    )}
                    <button
                      className="mention"
                      onClick={() => inspect("knowledge")}
                    >
                      Browse related documents
                    </button>{" "}
                  </>
                )}
              </section>
            ) : !known ? (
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
                {stage === 0 && (
                  <p>
                    Check{" "}
                    <button
                      className="mention"
                      onClick={() =>
                        server
                          ? inspect("sources")
                          : ha
                            ? select(1, 1)
                            : select(2, 2)
                      }
                    >
                      {server ? "SRV-01" : ha ? "CP-02" : "SW-01"}
                    </button>{" "}
                    first.
                  </p>
                )}
                <details
                  onToggle={(e) => {
                    if (e.currentTarget.open) setFollow(false);
                  }}
                >
                  <summary>Evidence</summary>
                  <div className="check">
                    <ToolCallCard
                      name={current[2]}
                      result={current[3]}
                      defaultOpen
                      status="success"
                    />
                  </div>
                </details>
                {stage === 0 && (
                  <button
                    className="samples-link"
                    onClick={() => inspect("snapshot")}
                  >
                    <svg
                      width="15"
                      height="15"
                      viewBox="0 0 16 16"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.4"
                    >
                      <path d="M2 1v13h13M4 10l3-4 3 2 4-6" />
                    </svg>
                    Samples
                  </button>
                )}
                {stage === 4 && (
                  <SmartRecommendation
                    title="Next check"
                    options={(server
                      ? [
                          [
                            "Review SRV-01",
                            "Compare CPU pressure and local wait.",
                          ],
                          ["Compare the probes", "Check the latest latencies."],
                        ]
                      : options(ha)
                    ).map(([label, reason], i) => ({
                      id: String(i),
                      label,
                      reason,
                      signal: i ? 2 : 3,
                    }))}
                    onAccept={(o) => choose(o.label)}
                    onUndo={() => choose(null)}
                  />
                )}
              </section>
            )}
            <section
              className="history"
              aria-label="Conversation"
              aria-live="polite"
            >
              {messages.map((m, i) =>
                m.q ? (
                  <div className="bubble" key={i}>
                    <div dir="auto">{m.q}</div>
                  </div>
                ) : (
                  <div key={i}>
                    <article>
                      <TypedAnswer
                        text={m.ans}
                        animate={Boolean(m.fresh)}
                        onDone={() =>
                          update((old) =>
                            old.map((o, j) =>
                              j === i ? { ...o, fresh: false } : o,
                            ),
                          )
                        }
                      />
                      {!m.fresh && (
                        <>
                          {m.sources.length > 0 && (
                            <details className="answer-sources">
                              <summary>
                                {m.sources.length === 1
                                  ? "1 source"
                                  : m.sources.length + " sources"}
                              </summary>
                              {m.sources.map((source, index) => (
                                <div
                                  className="check"
                                  key={source.title + index}
                                >
                                  <ToolCallCard
                                    name={source.title}
                                    result={source.result}
                                    status="success"
                                    defaultOpen
                                  />
                                </div>
                              ))}
                            </details>
                          )}
                          <MessageActions
                            text={m.ans}
                            actions={["copy", "feedback"]}
                          />
                        </>
                      )}
                    </article>
                    {inHistory && completedAfter === i + 1 && activity}
                  </div>
                ),
              )}
              {chat.isPending && <p role="status">Thinking…</p>}
              {pending && (
                <ReplyProgress answer={pending} onReady={finishReply} />
              )}
            </section>
          </div>
          <div className="composer">
            {!pending && !detail && known && (
              <div className="suggestions">
                {[
                  suggestion,
                  stage === 4 ? "What happened before?" : steps[4][4],
                ].map((q) => (
                  <button className="question" key={q} onClick={() => ask(q)}>
                    <Icon name="reply" size={14} />
                    {q}
                  </button>
                ))}
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                ask(draft);
              }}
            >
              <textarea
                ref={composer}
                dir="auto"
                maxLength={2000}
                rows="2"
                value={draft}
                onFocus={() => setFollow(false)}
                onChange={(e) => edit(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    ask(draft);
                  }
                }}
                aria-label="Ask Atlas"
                placeholder={device ? "Ask about " + context : "Ask Atlas"}
              />
              <div className="actions">
                <span className="context">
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
                </span>
                <span className="spacer" />
                <button
                  className="send"
                  aria-label="Send"
                  disabled={!draft.trim() || !!pending || chat.isPending}
                >
                  <Icon name="arrow" size={18} />
                </button>
              </div>
            </form>
          </div>
        </aside>
      </main>
    </>
  );
}
