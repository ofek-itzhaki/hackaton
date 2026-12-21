"""One investigation, from its first event to the stored report. Runs after the response.

alert or button -> router.start_run -> investigate -> snapshot -> agent -> archive -> last event
"""

import logging

from app.contracts.agent import Step
from app.contracts.incidents import Event, Run
from app.core.dependencies import Services

from .replay import replayable


async def investigate(deps: Services, run: Run):
    seq = 0

    def emit(kind, label, step=None, detail=None, failed=None):
        nonlocal seq
        seq += 1
        event = Event(seq=seq, type=kind, label=label, step=step, detail=detail, failed=failed)
        deps.incidents.record(run.id, event)

    try:
        emit("investigation.started", "Review started")
        case = deps.incidents.get(run.incident_id)
        snapshot = await deps.integrations.snapshot(case)
        deps.archive.save_snapshot(case.id, run.id, snapshot)
        report = None
        async for update in deps.agent.investigate(
            case, snapshot, news=lambda: deps.incidents.take(case.id, run.id), run_id=run.id
        ):
            if isinstance(update, Step):
                emit(update.type, update.label, update.step, update.detail, update.failed)
            else:
                # The scenario stays on the server: it decides the replay, never the review.
                report = update.model_copy(
                    update={"run_id": run.id, "replayable": replayable(case.scenario, snapshot)}
                )
        if report is None:
            raise RuntimeError("The agent ended without a report")
        # Store it before the last event, which makes the screen read it again.
        deps.archive.save_report(run.id, report)
        emit("investigation.completed", "Review complete")
    except Exception:
        logging.exception("Investigation failed")
        emit("investigation.failed", "A provider failed")
