import { useRef, useState } from "react";
import { Button, Pressable } from "@/components/ui/button";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { DeviceMenu, DevicePreview, MapOptions, vendors } from "./devices";
import { Routes } from "./routes";
import { MapNotes } from "./SidePanel";
import { Control, Icon } from "./ui";

/**
 * The map: six devices, the links between them and what Atlas noted on them.
 * Everything drawn here comes from the measured moment passed in.
 */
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
export function MapCanvas({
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
          className="max-lg:w-8 max-lg:px-0"
          aria-label="Find a device"
          title="Find a device (Cmd or Ctrl + K)"
          onClick={() => inspect("devices")}
        >
          <svg
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth="1.8"
            fill="none"
            aria-hidden="true"
          >
            <circle cx="10" cy="10" r="6.5" />
            <path d="m15 15 6 6" />
          </svg>
          <span className="max-lg:hidden">Devices</span>
        </Button>
      </div>
      <MapOptions prefs={prefs} setPrefs={setPrefs} />
      <div className="mode">
        <SegmentedControl
          aria-label="Map view"
          value={mode}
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
                  <Pressable
                    className="faultLabel"
                    onClick={() => select(2, 2)}
                  >
                    {devices[2].facts.port ?? "Port"}
                  </Pressable>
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
                      <Pressable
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
                      </Pressable>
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
        <Pressable className="percent" onClick={fit} aria-label="Reset zoom">
          {Math.round(scale * 100)}%
        </Pressable>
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

// A finding that names no device sits on the first device of the layer it checked.
const home = { 1: 0, 2: 2, 3: 4 };
/** Every conclusion Atlas has reached so far, pinned next to its device. */
export function mapNotes({ plan, prefix, devices, messages, select }) {
  return [
    ...plan.flatMap((p, k) => {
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
          key: [prefix, "check", k].join("-"),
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
}
