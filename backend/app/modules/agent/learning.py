"""Turns a solved fault into a Knowledge document for later reviews, also when the report
suspected something else.

Only a person adds one. A report alone is a suspicion and teaches nothing.
"""

from app.contracts.agent import Report, Solved
from app.contracts.incidents import Incident


def document_name(report: Report) -> str:
    """One document per report, so adding the same report twice finds the first one."""
    return f"solved-{report.incident_id}-{report.run_id}.md"


def solved_document(incident: Incident, report: Report, solved: Solved, confirmed_at: str) -> str:
    """Markdown, one paragraph per part, so a search matches the part that answers it.

    Holds what was measured and what fixed it. Never the incident title or its scenario.
    """
    about = [
        ("Component", incident.component),
        ("Service", incident.service),
        ("Path", incident.path),
        ("Datacenter", incident.datacenter_id),
    ]
    helped = solved.report_helped is not False
    # Five findings end with the decision. When the report did not help, the decision is
    # what it suspected, and only the four checks before it count as measured.
    decision = report.findings[4:] if not helped and len(report.findings) == 5 else []
    checked = [f for f in report.findings if f.tool and f not in decision]
    lines = [
        "# A fault a person confirmed as solved"
        if helped
        else "# A fault solved in another way than the report suggested",
        "\n".join(f"{label}: {value}" for label, value in about if value),
        f"Source: {incident.id}, investigation {report.run_id}, "
        f"confirmed by a person on {confirmed_at}.",
        "## What was measured\n" + "\n".join(f"- {f.title}. {f.text}" for f in checked)
        if checked
        else "## What was measured\nNothing was measured.",
    ]
    if not helped:
        # Kept apart and named, so a search that finds it never reads it as what worked.
        concluded = [f"- {f.title}. {f.text}" for f in decision]
        if report.recovery:
            concluded.append(f"- The report said: {report.recovery}")
        lines.append(
            "## What the report suspected, and was not the fix\n"
            + ("\n".join(concluded) or "The report reached no conclusion.")
        )
    lines.append(
        ("## What fixed it\n" if helped else "## How it was actually fixed\n") + solved.note.strip()
    )
    if solved.cause:
        lines.append("## Confirmed cause\n" + solved.cause.strip())
    if helped and report.recovery:
        lines.append("## The recommendation that was followed\n" + report.recovery)
    lines.append(
        "## How to use this\nThis shows what worked once. It suggests what to check and proves "
        "nothing about a new fault. Compare the measurements of the new fault with the ones "
        "above before you recommend the same fix."
        + (
            ""
            if helped
            else " Here the report's suspicion was not the fix: when the measurements match, "
            "check what actually fixed it before you repeat that suspicion."
        )
    )
    return "\n\n".join(lines) + "\n"
