import { ms } from "./measured";

const stops = [
  [70, 168, "Probes", "Impact"],
  [292, 62, "ClusterXL", "Gateways"],
  [335, 168, "Cisco", "Switches"],
  [292, 278, "ONTAP", "Storage"],
  [582, 168, "Runbook", "Decision"],
];
const rails = [
  "M70 168 H124 Q146 168 160 147 L201 83 Q215 62 240 62 H409 Q430 62 446 83 L495 147 Q510 168 531 168 H582",
  "M70 168 H582",
  "M70 168 H124 Q146 168 160 189 L201 257 Q215 278 240 278 H409 Q430 278 446 257 L495 189 Q510 168 531 168 H582",
];
export function Routes({ ha, snapshot, stage, select, tick, live, pause }) {
  const errors = snapshot.errors || snapshot.errorsB || snapshot.errors;
  const notes = [
    ms(snapshot.s.probe_a_ms),
    snapshot.down
      ? "CP-02 down"
      : snapshot.s.sync == null
        ? "Not measured"
        : snapshot.s.sync === "in_sync"
          ? "In sync"
          : "Not in sync",
    snapshot.portDown || snapshot.portDownB
      ? "Port down"
      : snapshot.phase === "0"
        ? "Baseline"
        : errors == null
          ? "Not measured"
          : errors + " CRC",
    ms(snapshot.s.volume_ms),
    snapshot.phase === "1"
      ? ha
        ? "Notify NOC"
        : "Page team"
      : snapshot.phase === "2"
        ? "Recovered"
        : snapshot.phase === "warn"
          ? snapshot.server
            ? "Check host"
            : "Check link"
          : "Monitor",
  ];
  return (
    <div className="metro">
      <svg
        viewBox="0 0 650 345"
        role="group"
        aria-label="Recorded evidence routes"
      >
        {rails.map((d, i) => (
          <g key={d}>
            <path
              data-link={"route-" + (i + 1)}
              d={d}
              stroke={["#5486ac", "#d77550", "#449884"][i]}
              opacity={live === i + 1 ? 1 : 0.65}
              fill="none"
              strokeWidth="3"
            />
            {live === i + 1 && !pause && (
              <circle className="train" r="5" fill="white">
                <animateMotion dur="3s" path={d} repeatCount="indefinite" />
              </circle>
            )}
          </g>
        ))}
        {tick >= 4 && (
          <g stroke="#a35b36" strokeWidth="2" fill="none" strokeDasharray="4 4">
            <path
              data-link="recheck"
              d={
                ha
                  ? "M367 278C538 278 538 62 367 62"
                  : "M367 278C475 278 475 168 367 168"
              }
            />
            <path
              d={ha ? "M377 53L365 62L377 71" : "M377 159L365 168L377 177"}
              strokeDasharray="none"
            />
            <text
              x={ha ? 467 : 436}
              y={ha ? 131 : 228}
              fill="#a35b36"
              stroke="none"
              fontSize="13"
            >
              ×1
            </text>
          </g>
        )}
        {stops.map(([x, y, title, label], i) => (
          <g
            key={title}
            transform={"translate(" + x + " " + y + ")"}
            role="button"
            tabIndex="0"
            aria-label={"Inspect " + label}
            onClick={() => select(i)}
            onKeyDown={(e) => {
              if (["Enter", " "].includes(e.key)) {
                e.preventDefault();
                select(i);
              }
            }}
          >
            {live === i && (
              <circle r="23" className="ripple" stroke="#e16944" fill="none" />
            )}
            <circle
              data-station={i}
              r="14"
              stroke={stage === i ? "#cb5032" : "#53555b"}
              strokeWidth="2"
              fill="white"
            />
            <circle r="6" fill={live === i ? "#df6444" : "#d0d1d4"} />
            <text
              textAnchor="middle"
              y="-30"
              fill={stage === i ? "#cb5032" : "#28292e"}
              fontWeight="600"
              fontSize="17"
            >
              {title}
            </text>
            <text
              textAnchor="middle"
              y="39"
              fill={
                (i === 1 && snapshot.down) ||
                (i === 2 && (errors > 0 || notes[2] === "Port down"))
                  ? "#b43428"
                  : "#545962"
              }
              fontSize="14"
              fontFamily="Menlo,monospace"
            >
              {notes[i]}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
