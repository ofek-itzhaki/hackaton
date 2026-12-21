import { AlertList } from "../incidents/AlertList";
import { EventQueue } from "../incidents/EventQueue";
import { IncidentEvents } from "../incidents/IncidentEvents";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Pressable } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty";
import { links } from "@/lib/route";
import { useAskAtlas, useRunNextCheck } from "../agent/mutations";
import { CallIntro } from "../incidents/CallIntro";
import { CHECKS } from "../incidents/live";
import { LiveRun } from "../incidents/LiveRun";
import { useStartRun } from "../incidents/mutations";
import { useDeliveries } from "../incidents/stream";
import { SourcePanel } from "../integrations/SourcePanel";
import { KnowledgePanel } from "../knowledge/KnowledgePanel";
import { UsedKnowledge } from "../knowledge/UsedKnowledge";
import { Activity, useReplay } from "./activity";
import { AtlasHeader } from "./AtlasHeader";
import { useAutoScroll } from "./autoscroll";
import { Composer, Conversation } from "./Conversation";
import { Explorer, panels } from "./devices";
import { Finding } from "./Finding";
import { MapCanvas, mapNotes } from "./MapCanvas";
import {
  investigationPlan,
  makeNodes,
  ownerOf,
  sampleAt,
  suspect,
} from "./measured";
import { Playbar } from "./Playbar";
import {
  countFindings,
  effort,
  furthestStep,
  livePlan,
  reachedStation,
} from "./progress";
import { LAST_PHASE, livePhase } from "./replay";
import { ReportCard } from "./ReportCard";
import { downloadReport, Notes, ReportView, reportTasks } from "./ReportView";
import { Samples } from "./Samples";
import { SidePanel } from "./SidePanel";
import { Suggestions } from "./Suggestions";
import {
  patchThread,
  readThread,
  sendQuestion,
  useThread,
  wasAsked,
} from "./thread";
import { Icon, labels } from "./ui";

/**
 * The incident screen. It holds the state that the areas share and passes it
 * down. Each area is its own file: the map (MapCanvas), the finding (Finding),
 * the report (ReportView), samples (Samples), the run (Playbar, AtlasHeader,
 * LiveRun) and the chat (Conversation, Suggestions).
 */
// Long enough for Atlas to fly home and the finale to play.
const REPORT_DELAY_MS = 1900;
// These stay open while the reader moves around the map.
const lasting = (panel) =>
  panel === "report" || panel === "knowledge" || panel === "events";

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
    // The recommendations a person ticked, by their text. A new report starts unticked.
    [done, setDone] = useState([]);
  const tasks = reportTasks(report, done);
  const check = (label, on) =>
    setDone((old) => (on ? [...old, label] : old.filter((l) => l !== label)));
  const thread = useThread(incident.id);
  const deliveries = useDeliveries(incident.id).data;
  const { messages, draft, asking, pending } = thread;
  const patch = (change) => patchThread(incident.id, change);
  const edit = (text) => patch(() => ({ draft: text }));
  // The side panel: "report", "knowledge", "events" or closed. `shown` lags while it closes.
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
    : livePlan(checks, labels);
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
  // A finding stays hidden until the run has reached it. The summary waits for all.
  const reached = (i) => completed || reachedStation(checks, i);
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
    downloadReport({ incident, report, nextCheck, checked, handoff, tasks });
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
      findings={countFindings(report.findings)}
      effort={effort(report)}
      open={sheet === "report"}
      still={!replaying && openedOn === run?.id}
      onOpen={() => inspect("report")}
    />
  );
  // Everything behind what the chat says: each finished check and each answer.
  const cited = [
    ...steps.flatMap((s, i) =>
      reached(i) ? [{ title: s[2], result: s[3], use: s[0] }] : [],
    ),
    ...messages.flatMap((m, i) =>
      m.q === undefined
        ? m.sources.map((s) => ({ ...s, use: messages[i - 1]?.q ?? "Chat" }))
        : [],
    ),
  ];
  const inHistory =
    end && completedAfter > 0 && messages.length >= completedAfter;
  const notes = mapNotes({
    plan: plan.slice(0, end || !replaying ? plan.length : tick),
    prefix: replaying ? "replay" : run?.id,
    devices,
    messages,
    select,
  });
  const status = held
    ? "Taking the call"
    : idle
      ? "Ready"
      : failed
        ? "Stopped"
        : running
          ? "Investigating · " +
            (furthestStep(checks, step) + 1) +
            " of " +
            CHECKS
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
          <MapCanvas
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
              topology,
            }}
            tick={replaying ? tick : 0}
            notes={notes}
            hold={() => setFollow(false)}
            queue={
              <EventQueue rows={deliveries} onOpen={() => inspect("events")} />
            }
          />
          <Playbar
            end={end}
            pause={pause}
            running={running}
            run={run}
            playback={playback}
            stage={stage}
            live={live}
            select={select}
            follow={follow}
            onFollow={() => {
              if (!follow && !running) {
                if (replaying) play();
                else playback();
              }
              setFollow(!follow);
            }}
          />
        </section>
        <SidePanel
          title={panels[shown] ?? "Report"}
          open={Boolean(sheet)}
          focus={asked}
          onClose={closeSheet}
        >
          {shown === "alerts" ? (
            <AlertList id={incident.id} />
          ) : shown === "events" ? (
            <IncidentEvents id={incident.id} />
          ) : shown === "sources" ? (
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
              evidence={cited}
              run={running || replaying ? undefined : run?.id}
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
            <ReportView
              incident={incident}
              report={report}
              nextCheck={nextCheck}
              checked={checked}
              tasks={tasks}
              onCheck={check}
              handoff={handoff}
              onEditHandoff={() => inspect("notes")}
              onSave={save}
            />
          ) : null}
        </SidePanel>
        <aside aria-label="Incident chat">
          <AtlasHeader
            flight={{
              telemetry,
              clock,
              phase,
              paused: pause,
              done: end,
              live: running,
              ha,
            }}
            chatAction={pending || asking ? "think" : draft ? "input" : "idle"}
            runState={runState}
            mark={idle || held ? "" : end ? "✓" : pause ? "Ⅱ" : ""}
            status={status}
            inspect={inspect}
            hold={() => setFollow(false)}
            again={
              state === "completed" && !startRun.isPending
                ? () => startRun.mutate(incident.id)
                : undefined
            }
            sheet={sheet}
            closeSheet={closeSheet}
            tools={tools}
            events={deliveries?.length}
          />
          <div className="thread" ref={scroll}>
            <CallIntro
              incident={incident}
              stage={callStage}
              onGreeted={onGreeted}
            />
            {startRun.error && <p role="alert">{startRun.error.message}</p>}
            <Finding
              known={known}
              follow={follow}
              stage={stage}
              device={device}
              finding={current}
              explanation={explanation}
              first={first}
              server={server}
              devices={devices}
              inspect={inspect}
              select={select}
            />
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
              <Suggestions
                nextCheck={
                  nextCheck && completed && end && !checked && !asking
                    ? nextCheck
                    : null
                }
                onNextCheck={runNext}
                questions={[
                  suggestion,
                  stage === 4 ? "What happened before?" : steps.at(-1)?.[4],
                ].filter((q) => q && !messages.some((m) => m.q === q))}
                ask={ask}
              />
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
                <Pressable aria-label="Clear context" onClick={() => select(0)}>
                  <Icon name="cross" size={13} />
                </Pressable>
              )}
            </Composer>
          </div>
        </aside>
      </main>
    </>
  );
}
