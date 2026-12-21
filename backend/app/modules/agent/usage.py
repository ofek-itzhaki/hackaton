"""What each investigation took: time, checks, model calls and tokens. Reads stored results."""

from app.contracts.agent import Investigation, ToolCall
from app.contracts.incidents import IncidentProvider
from app.core.archive import Archive


def investigations(incidents: IncidentProvider, archive: Archive) -> list[Investigation]:
    """Every investigation of every incident, newest first. Never calls the model."""
    reports = archive.reports()
    found = []
    for incident in incidents.list():
        for run in incidents.runs(incident.id):
            report = reports.get(run.id)
            found.append(
                Investigation(
                    run_id=run.id,
                    incident_id=incident.id,
                    datacenter_id=incident.datacenter_id,
                    component=incident.component,
                    service=incident.service,
                    severity=incident.severity,
                    started_at=run.created_at,
                    run_status=run.status,
                    report_status=report.status if report else None,
                    classification=report.scenario if report else None,
                    duration_s=report.duration_s if report else None,
                    checks=report.checks if report else None,
                    failed_checks=sum(1 for call in archive.tool_calls(run.id) if call.error),
                    usage=report.usage if report else None,
                )
            )
    return sorted(found, key=lambda i: i.started_at, reverse=True)


def checks(incidents: IncidentProvider, archive: Archive, run_id: str) -> list[ToolCall]:
    """The tools one investigation called, in order. NotFound for an unknown investigation."""
    incidents.get_run(run_id)
    return archive.tool_calls(run_id)
