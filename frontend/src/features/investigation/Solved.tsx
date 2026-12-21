import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Textarea } from "@/components/ui/textarea";
import type { Schema } from "@/lib/api";
import { links } from "@/lib/route";
import { useConfirmSolved } from "../agent/mutations";
import { knowledgeQueries } from "../knowledge/queries";
import { solvedDocument } from "../knowledge/solved";

/** The cause a person confirmed. Atlas's conclusion stays a suspicion. */
export function ConfirmedCause({ cause }: { cause?: string | null }) {
  if (!cause) return null;
  return (
    <section
      className="grid gap-1 rounded-md border border-border p-4"
      aria-label="Confirmed cause"
    >
      <span className="flex flex-wrap items-center gap-2">
        <b className="text-sm font-semibold">Confirmed cause</b>
        <Badge tone="success">Confirmed by a person</Badge>
      </span>
      <p dir="auto" className="text-base">
        {cause}
      </p>
    </section>
  );
}

/** Lets a person add a finished report to Knowledge, once, after the fault was solved. */
export function SolvedAction({ report }: { report: Schema["Report"] }) {
  const finished =
    Boolean(report.run_id) &&
    (report.status === "complete" || report.status === "partial");
  const list = useQuery({ ...knowledgeQueries.list(), enabled: finished });
  const [open, setOpen] = useState(false);
  if (!finished) return null;
  const added = solvedDocument(list.data, report);
  if (added)
    return (
      <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        <Badge tone="success">Added to Knowledge</Badge>
        Later reviews can find what fixed it.
        <Button
          variant="link"
          size="sm"
          onClick={() => {
            location.hash = links.incidentLibrary(report.incident_id);
          }}
        >
          Open in Library
        </Button>
      </p>
    );
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          disabled={list.isPending}
          aria-haspopup="dialog"
          onClick={() => setOpen(true)}
        >
          Mark as solved
        </Button>
        <span className="text-sm text-muted-foreground">
          Adds what fixed it to Knowledge for later reviews.
        </span>
      </div>
      {open && <SolvedForm report={report} onDone={() => setOpen(false)} />}
    </Dialog>
  );
}

function SolvedForm({
  report,
  onDone,
}: {
  report: Schema["Report"];
  onDone: () => void;
}) {
  const solved = useConfirmSolved();
  const [note, setNote] = useState("");
  const [helped, setHelped] = useState<"yes" | "no">("yes");
  const [cause, setCause] = useState(report.confirmed_cause ?? "");
  return (
    <DialogContent className="sm:max-w-md">
      {/* The legacy stylesheet draws a frame around every form. */}
      <form
        className="grid gap-4 rounded-none border-0 p-0 shadow-none"
        onSubmit={(e) => {
          e.preventDefault();
          solved.mutate(
            {
              incident_id: report.incident_id,
              body: {
                note,
                cause: cause.trim() || null,
                report_helped: helped === "yes",
              },
            },
            { onSuccess: onDone },
          );
        }}
      >
        <DialogHeader>
          <DialogTitle>Mark as solved</DialogTitle>
          <DialogDescription>
            The measurements of this report and your note become a shared
            document. Later reviews read it as a suggestion, not as proof.
          </DialogDescription>
        </DialogHeader>
        <Field>
          <FieldLabel>
            Did the report&apos;s advice fix it?
          </FieldLabel>
          <SegmentedControl
            aria-label="Did the report's advice fix it?"
            fullWidth
            value={helped}
            onChange={setHelped}
            options={[
              { value: "yes", label: "Yes" },
              { value: "no", label: "No, another way" },
            ]}
          />
          {helped === "no" && (
            <FieldDescription>
              The report&apos;s suspicion is kept as what was not the fix.
            </FieldDescription>
          )}
        </Field>
        <Field>
          <FieldLabel htmlFor="solved-note">What fixed it</FieldLabel>
          <Textarea
            id="solved-note"
            required
            dir="auto"
            maxLength={2000}
            placeholder="Replaced the cable between SW-01 and SRV-01"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="solved-cause">Confirmed cause</FieldLabel>
          <Input
            id="solved-cause"
            dir="auto"
            maxLength={500}
            placeholder="Optional"
            value={cause}
            onChange={(e) => setCause(e.target.value)}
          />
          <FieldDescription>
            Only if you checked it. Leave it empty when the cause is still a
            suspicion.
          </FieldDescription>
        </Field>
        {solved.error && (
          <p role="alert" className="text-sm text-destructive">
            {solved.error.message}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="secondary" onClick={onDone}>
            Cancel
          </Button>
          <Button type="submit" disabled={solved.isPending || !note.trim()}>
            {solved.isPending ? "Adding…" : "Add to Knowledge"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  );
}
