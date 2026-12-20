import type { Schema } from "@/lib/api";

/** The log entries an answer is based on. */
export function LogLines({ entries }: { entries: Schema["LogEntry"][] }) {
  return (
    <details className="log-lines" open>
      <summary>
        {entries.length === 1 ? "1 log entry" : entries.length + " log entries"}
      </summary>
      <ol>
        {entries.map((entry, i) => (
          <li key={i} data-level={entry.level}>
            <time dateTime={entry.observed_at} title={entry.observed_at}>
              {entry.observed_at.slice(11, 19)}
            </time>
            <span className="log-level">{entry.level}</span>
            <span className="log-place">
              <b>{entry.device}</b> {entry.datacenter_id}
            </span>
            <span className="log-message">{entry.message}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}
