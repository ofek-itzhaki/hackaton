import { Pressable } from "@/components/ui/button";

/** The result of a run, as a document in the chat. Opens the full report. */
export function ReportCard({
  findings,
  effort,
  open,
  still,
  onOpen,
}: {
  findings: number;
  /** "7 checks · 42 s", only when the review measured it. */
  effort?: string | null;
  open: boolean;
  /** Already there when the chat opened, so it does not enter. */
  still: boolean;
  onOpen: () => void;
}) {
  return (
    <Pressable
      className="report-card"
      data-still={still || undefined}
      aria-label="Open report"
      aria-expanded={open}
      onClick={onOpen}
    >
      <span className="report-page" aria-hidden="true">
        <i />
        <i />
        <i />
        <i />
      </span>
      <span className="report-text">
        <b>Incident report</b>
        <span>
          {findings} {findings === 1 ? "finding" : "findings"}
          {effort && " · " + effort}
        </span>
      </span>
      <svg
        aria-hidden="true"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M9 6l6 6-6 6" />
      </svg>
    </Pressable>
  );
}
