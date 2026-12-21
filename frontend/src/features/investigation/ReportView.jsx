import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import { TagInput } from "@/components/ui/tag-input";
import { Textarea } from "@/components/ui/textarea";
import { ago } from "@/lib/time";
import { ConfirmedCause, SolvedAction } from "./Solved";
import { Icon } from "./ui";
import { direction } from "../knowledge/direction";
import { Mixed } from "../knowledge/Mixed";

/** The review checklist: the report's recommendations, with the ones a person ticked. */
export function reportTasks(report, done) {
  return (report.recommendations ?? []).map((label, i) => ({
    id: String(i),
    label,
    done: done.includes(label),
  }));
}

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
          <span>
            {report.confirmed_cause
              ? "Cause confirmed by a person"
              : "Cause unconfirmed"}
          </span>
          <span>No configuration changes</span>
        </div>
      </div>
      <p
        className="finding-text"
        dir={direction(report.findings.at(-1)?.text ?? "")}
      >
        <Mixed text={report.findings.at(-1)?.text ?? ""} />
      </p>
      <ConfirmedCause cause={report.confirmed_cause} />
      <p className="report-recovery" dir={direction(report.recovery)}>
        <Mixed text={report.recovery} />
      </p>
      {nextCheck && (
        <p className="report-chosen">
          Next check · {nextCheck.label} · {checked ? "Done" : "Not run"}
        </p>
      )}
      <SolvedAction report={report} />
      <section
        className="grid gap-3 rounded-md border border-border p-5"
        aria-label="Review checklist"
      >
        <div className="flex items-baseline justify-between gap-2">
          <b className="text-base font-semibold">Review checklist</b>
          <span className="text-sm text-muted-foreground tabular-nums">
            {tasks.filter((t) => t.done).length}/{tasks.length}
          </span>
        </div>
        <Progress
          aria-label="Checklist progress"
          value={
            (100 * tasks.filter((t) => t.done).length) / (tasks.length || 1)
          }
        />
        {tasks.map((task) => (
          <label
            key={task.id}
            dir={direction(task.label)}
            className="flex items-start gap-3 text-base"
          >
            <Checkbox
              checked={task.done}
              onCheckedChange={(done) =>
                onCheck(task.label, done === true)
              }
            />
            <span>
              <Mixed text={task.label} />
            </span>
          </label>
        ))}
      </section>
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
            <Badge key={tag} shape="tag">
              {tag}
            </Badge>
          ))}
        </div>
        {handoff.note && <p dir="auto">{handoff.note}</p>}
        <Button variant="secondary" onClick={onSave}>
          <Icon name="download" />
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
    (report.confirmed_cause
      ? "Cause confirmed by a person: " + report.confirmed_cause
      : "Cause unconfirmed") + ". No changes made by the agent.",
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
      <Field>
        <FieldLabel htmlFor="handoff-owner">Next owner</FieldLabel>
        <Input
          id="handoff-owner"
          maxLength={60}
          value={handoff.owner}
          onChange={(e) => patch({ owner: e.target.value })}
          placeholder="Team or on-call lead"
        />
      </Field>
      <Field>
        <FieldLabel htmlFor="handoff-tags">Tags</FieldLabel>
        <TagInput
          id="handoff-tags"
          value={handoff.tags}
          onChange={(tags) => patch({ tags })}
          placeholder="Add tag"
        />
        <FieldDescription>Press Enter to add a tag.</FieldDescription>
      </Field>
      <Field>
        <FieldLabel htmlFor="handoff-note">Handoff note</FieldLabel>
        <Textarea
          id="handoff-note"
          value={handoff.note}
          dir="auto"
          maxLength={700}
          placeholder="What still needs checking?"
          onChange={(e) => patch({ note: e.target.value })}
        />
        <FieldDescription className="text-end tabular-nums">
          {handoff.note.length}/700
        </FieldDescription>
      </Field>
      <Button onClick={save} variant="secondary">
        Download report with notes
      </Button>
    </div>
  );
}
