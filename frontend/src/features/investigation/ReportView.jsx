import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ProgressTracker } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import { TagInput } from "@/components/ui/tag-input";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { ago } from "@/lib/time";
import { Icon } from "./ui";

/** The steps of the review checklist in the report. */
export const reportSteps = [
  "Review both gateway states",
  "Check interface counters",
  "Confirm service recovery",
];

/** The stored report, the review checklist and the shift handoff. */
export function ReportView({
  incident,
  report,
  nextCheck,
  checked,
  tasks,
  onCheck,
  handoff,
  onEditHandoff,
  onSave,
}) {
  return (
    <div className="detail report-view">
      <div className="report-hero">
        <span className="eyebrow">
          {incident.id} · {incident.datacenter_id} ·{" "}
          {incident.severity === "critical" ? "Critical" : "Warning"} ·{" "}
          {ago(incident.opened_at)}
        </span>
        <h2>{incident.title}</h2>
        <div className="report-flags">
          <span>Cause unconfirmed</span>
          <span>No configuration changes</span>
        </div>
      </div>
      <p>{report.findings.at(-1)?.text}</p>
      <p className="report-recovery">{report.recovery}</p>
      {nextCheck && (
        <p className="report-chosen">
          Next check · {nextCheck.label} · {checked ? "Done" : "Not run"}
        </p>
      )}
      <ProgressTracker
        title="Review checklist"
        steps={tasks}
        onChange={onCheck}
      />
      <div className="handoff-box">
        <Separator label="Shift handoff" />
        <div className="brief-row">
          <b>{handoff.owner.trim() || "Unassigned"}</b>
          <Button variant="ghost" size="sm" onClick={onEditHandoff}>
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
          onClick={onSave}
        >
          Download report
        </Button>
      </div>
    </div>
  );
}

/** Downloads the report as text, with the handoff and the checklist. */
export function downloadReport({
  incident,
  report,
  nextCheck,
  checked,
  handoff,
  tasks,
}) {
  const text = [
    incident.title,
    incident.datacenter_id + " • Lab incident review",
    ...report.findings.map(
      (f) =>
        f.title +
        "\n" +
        f.text +
        "\n" +
        f.tool +
        " " +
        JSON.stringify(f.result),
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

export function Notes({ handoff, update, save }) {
  const patch = (next) => update((old) => ({ ...old, ...next }));
  return (
    <div className="shift">
      <p>Download the report to keep these notes.</p>
      <TextField
        label="Next owner"
        maxLength={60}
        value={handoff.owner}
        onChange={(e) => patch({ owner: e.target.value })}
        placeholder="Team or on-call lead"
      />
      <TagInput
        label="Tags"
        value={handoff.tags}
        onChange={(tags) => patch({ tags })}
        placeholder="Add tag"
        hint="Press Enter to add a tag."
      />
      <TextArea
        label="Handoff note"
        value={handoff.note}
        dir="auto"
        minRows={3}
        maxRows={7}
        counter
        maxLength={700}
        placeholder="What still needs checking?"
        onChange={(e) => patch({ note: e.target.value })}
      />
      <Button onClick={save} variant="secondary">
        Download report with notes
      </Button>
    </div>
  );
}
