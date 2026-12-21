import type { Schema } from "@/lib/api";
import type { Check } from "../incidents/live";

/** One finished check of a live run, as the map pins it. */
export type PlanStep = {
  stage: number;
  label: string;
  finding: string;
  detail: string;
  /** False for a check that failed: it found nothing, so it shows no fault. */
  issue?: boolean;
};

// How the server titles a check that found nothing. Reports stored before the
// Hebrew wording keep the English one.
const NOT_CHECKED = "לא נבדק";
const WAS_NOT_CHECKED = [NOT_CHECKED, "Not checked"];

/**
 * The finished checks of a live run. A failed check reads as not checked, and
 * a station checked again is numbered, so two pins never share one label.
 */
export function livePlan(checks: Check[], labels: string[]): PlanStep[] {
  const seen = new Map<number, number>();
  return checks
    .filter((c) => c.done)
    .map((c) => {
      const n = (seen.get(c.step) ?? 0) + 1;
      seen.set(c.step, n);
      const label = labels[c.step] + (n > 1 ? " · check " + n : "");
      const title = c.title ?? "";
      if (!c.failed)
        return { stage: c.step, label, finding: title, detail: c.detail ?? "" };
      const finding = WAS_NOT_CHECKED.some((start) => title.startsWith(start))
        ? title
        : NOT_CHECKED + (title ? " · " + title : "");
      return { stage: c.step, label, finding, detail: "", issue: false };
    });
}

/** A station counts as reached once one of its checks answered. */
export const reachedStation = (checks: Check[], station: number) =>
  checks.some((c) => c.step === station && c.done && !c.failed);

/** The furthest station so far. A station checked again does not move it back. */
export const furthestStep = (checks: Check[], step: number) =>
  Math.max(step, ...checks.map((c) => c.step));

/** Findings with evidence. A station that was not checked is not a finding. */
export const countFindings = (findings: Schema["Finding"][]) =>
  findings.filter((f) => f.tool).length;

/** How much the review did, when it was measured: "7 checks · 42 s". */
export function effort(report: Schema["Report"]): string | null {
  const parts = [];
  if (report.checks != null)
    parts.push(report.checks + (report.checks === 1 ? " check" : " checks"));
  if (report.duration_s != null) {
    const s = Math.round(report.duration_s);
    parts.push(
      s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s",
    );
  }
  return parts.length ? parts.join(" · ") : null;
}
