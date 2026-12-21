import asyncio
import re

from app.contracts.agent import Answer, ConclusiveReport, Evidence, Finding, Report, Step
from app.contracts.incidents import Scenario
from app.contracts.integrations import Sample, Snapshot
from app.contracts.knowledge import Search
from app.core.errors import InvalidInput
from app.core.samples import GATEWAYS, SERVERS, STORAGE, SWITCHES, incident_sample, new_errors, slow

from . import next_check
from .readings import (
    cable_answer,
    cited,
    decision,
    gateways,
    impact,
    milliseconds,
    network,
    network_fault,
    recovery,
    standby_answer,
    storage,
    storage_fault,
)

THOUGHTS = [
    "Is it one server or both?",
    "Did a gateway fail over?",
    "Is the delay in the network or the server?",
    "Is the storage slow?",
    "What should we check first?",
]


# Words that name a device family, in English and Hebrew.
FAMILIES = {
    ("SW-01", "SW-02"): r"switch|cisco|nexus|crc|מתג|סיסקו",
    ("NetApp", "NA-01", "NA-02"): r"storage|netapp|volume|אחסון|נטאפ",
    ("CP-01", "CP-02"): r"gateway|check ?point|firewall|standby|failover|sync|שער|גיבוי|סנכרון",
    ("SRV-01", "SRV-02"): r"server|host|write|latency|slow|שרת|כתיב|איטי|האטה",
}
MAX_LOGS = 12


def follow(snapshot):
    """The next check the measurements point at. Reads the snapshot, never the scenario."""
    point = incident_sample(snapshot)
    if point is None:
        return None
    return next_check.choose(
        standby_down=snapshot.gateway.get("CP-02") == "down",
        waits_locally=(point.local_wait_ms or 0) > 0,
        link_suspect=network_fault(snapshot, point)[0] in ("errors", "port"),
    )


def measured_conclusion(
    snapshot: Snapshot, point: Sample, ha: bool, local: bool, fault: tuple[str, str | None]
) -> tuple[Scenario, str] | None:
    """Route only one directly observed fault at the time being investigated."""
    if snapshot.marks.impact_s is not None and point.t_s != snapshot.marks.impact_s:
        return None
    network_issue = fault[0] in ("errors", "port")
    storage_issue = storage_fault(snapshot, point)
    if sum((ha, local, network_issue, storage_issue)) != 1:
        return None
    if snapshot.missing and snapshot.mode != "live":
        return None
    missing = set(snapshot.missing)
    if storage_issue and not missing.intersection(STORAGE):
        return "storage", storage_tool(snapshot, point)
    if ha and not missing.intersection(GATEWAYS):
        return "ha", "health_summary"
    if network_issue and not missing.intersection(SWITCHES):
        return "network", "get_nd_fabric_network_analytics"
    if local and slow(point.probe_a_ms) and not missing.intersection(SERVERS):
        return "server", "servers_compare_writes"
    return None


def storage_tool(snapshot: Snapshot, point: Sample) -> str:
    if snapshot.mode == "recorded":
        return "ontap_get"
    return "get_volume_performance" if slow(point.volume_ms) else "get_lifs"


class RulesAgent:
    """Explains a snapshot with fixed rules. Works offline and never calls a model."""

    def __init__(self, knowledge, step_seconds=0.0):
        self.knowledge = knowledge
        self.step_seconds = step_seconds

    async def investigate(self, incident, snapshot, news=None, run_id=None):
        # The fixed rules read the snapshot only. Alerts that arrive meanwhile do not change them.
        report = self.report(incident, snapshot)
        for i, finding in enumerate(report.findings):
            yield Step(type="agent.thinking", step=i, label=THOUGHTS[i])
            await asyncio.sleep(self.step_seconds / 3)
            yield Step(type="tool.started", step=i, label=finding.tool)
            await asyncio.sleep(self.step_seconds * 2 / 3)
            yield Step(type="tool.completed", step=i, label=finding.title, detail=finding.text)
        yield report

    def report(self, incident, snapshot):
        point = incident_sample(snapshot)
        if point is None:
            return Report(
                incident_id=incident.id,
                status="pending",
                scenario=incident.scenario,
                findings=[],
                recovery="",
            )
        ha = "down" in (snapshot.gateway.get(g) for g in GATEWAYS)
        local = (point.local_wait_ms or 0) > 0
        fault = network_fault(snapshot, point)
        conclusion = measured_conclusion(snapshot, point, ha, local, fault)
        findings = []

        def add(finding, tool, fallback, question, answer):
            title, text = finding
            result = cited(snapshot, tool) or {"observed_at": point.observed_at, **fallback}
            findings.append(
                Finding(
                    title=title,
                    text=text,
                    tool=tool,
                    result=result,
                    question=question,
                    answer=answer,
                )
            )

        add(
            impact(snapshot, point, ha, fault),
            "servers_compare_writes",
            snapshot.hosts,
            "Is the other path a backup?",
            "No. It is a comparison point and does not prove failover.",
        )
        add(
            gateways(snapshot),
            "health_summary",
            snapshot.gateway,
            "Is standby a fault?",
            standby_answer(snapshot),
        )
        add(
            network(snapshot, point, fault, local),
            "get_nd_fabric_network_analytics",
            {"crc_delta": {s: new_errors(snapshot.samples, point, s) for s in SWITCHES}},
            "Is the cable faulty?",
            cable_answer(fault),
        )
        if local:
            findings[0].text += f" SRV-01 waited {point.local_wait_ms} ms locally before writing."
            findings[-1].result = {
                "switch": findings[-1].result,
                "host": snapshot.hosts.get("SRV-01", {}),
            }
        netapp = storage_fault(snapshot, point)
        add(
            storage(snapshot, point),
            storage_tool(snapshot, point),
            {"volume_ms": point.volume_ms, "interfaces": snapshot.interfaces},
            "Why check NetApp?",
            "A NetApp interface is down. Check its status with the storage team."
            if any(x.get("status") == "down" for x in snapshot.interfaces)
            else "Both servers share its volume, but it was not measured here."
            if point.volume_ms is None
            else "Both servers share its volume. Slow storage would delay both."
            if slow(point.volume_ms)
            else "Both servers share its volume. Steady latency makes it an unlikely cause.",
        )
        section = 5 if ha else 3
        query = "אחסון" if netapp else "יתירות" if ha else "שרת" if local else "אופטיקה"
        refs = self.knowledge.search(Search(query=query, scope=incident.id))
        add(
            decision(snapshot, ha, local, fault, netapp),
            "read_runbook",
            {
                "section": section if not local and not netapp else None,
                "references": [r.model_dump() for r in refs if r.id != "history"],
            },
            "Do I need to travel?",
            "Not yet. Start with remote checks.",
        )
        missing = [f"{device} was not measured" for device in snapshot.missing]
        report = Report(
            incident_id=incident.id,
            status="partial" if missing else "complete",
            scenario=conclusion[0] if conclusion else "unknown",
            findings=findings,
            next_check=follow(snapshot),
            recovery=recovery(snapshot),
            missing=missing,
            # The decision is advice only when a measurement pointed at something.
            recommendations=[findings[-1].text]
            if ha or local or netapp or fault[0] in ("errors", "port")
            else [],
        )
        if conclusion:
            return ConclusiveReport(**report.model_dump(), decisive_tool=conclusion[1])
        return report

    async def chat(self, question, report, snapshot, topology):
        q = question.question.strip()
        steps = report.findings
        exact = next((s for s in steps if s.question == q), None)
        refs = []

        def cite(i):
            s = steps[i]
            refs.append(Evidence(title=s.tool, result=s.result))
            return s.text

        def matches(pattern):
            return re.search(pattern, q, re.I)

        leads = 1 if "down" in (snapshot.gateway.get(g) for g in GATEWAYS) else 2
        if not steps:
            ans = "This incident was not investigated yet. Start the checks first."
        elif exact:
            cite(steps.index(exact))
            ans = exact.answer
        elif matches("history|previous|before|בעבר|קודמת"):
            ans = "The previous case involved a dirty fiber connector. It does not confirm the cause here."
            refs.extend(
                Evidence(title=r.name, result=r.model_dump())
                for r in self.knowledge.search(Search(query="INC-0042"))
                if r.id == "history"
            )
            if not refs:
                ans = "No matching history is available."
        elif matches("travel|on.site|לנסוע|להגיע|פיזית"):
            ans = cite(4) + " " + steps[4].answer
        elif matches("why|cause|problem|למה|סיבה|תקלה|עיכוב|איפה|איטי|diagnos"):
            ans = cite(leads) + " " + cite(3) + " " + cite(4)
        elif matches(r"gateway|standby|check ?point|גיבוי|cp-0|failover"):
            ans = cite(1)
        elif matches("cable|כבל"):
            cite(2)
            ans = steps[2].answer
        elif matches("crc|switch|sw-0|מתג|cisco|server|srv-0|שרת"):
            ans = cite(2) + " " + cite(0)
        elif matches("storage|netapp|na-0|אחסון"):
            ans = cite(3)
        elif matches("next|action|fix|recommend|לעשות|המלצ"):
            ans = cite(4)
        elif matches("impact|latency|slow|השפעה"):
            ans = cite(0)
        else:
            device = next((d for d in topology.devices if d.id == question.context), None)
            if device and matches(r"status|healthy|this|מצב|תקין"):
                ans = f"{device.id} · {device.status}"
                refs.append(Evidence(title=device.id, result=device.model_dump()))
            else:
                ans = "I can compare gateway, network, host and storage evidence for this incident."
        docs = self.knowledge.search(Search(query=q[:500], scope=question.incident_id))
        for doc in docs[:2]:
            refs.append(Evidence(title=doc.name, result=doc.model_dump()))
        if docs and len(refs) == min(len(docs), 2):
            ans = docs[0].excerpt
        if question.at_s is not None:
            at = next((s for s in snapshot.samples if s.t_s == question.at_s), None)
            if not at:
                raise InvalidInput("Unknown sample")
            refs.insert(0, Evidence(title=f"sample +{at.t_s}s", result=at.model_dump()))
            ans = (
                f"At +{at.t_s} s · A {milliseconds(at.probe_a_ms)}, "
                f"B {milliseconds(at.probe_b_ms)}. Incident review · " + ans
            )
        return Answer(ans=ans, sources=refs)

    async def run_next_check(self, check, snapshot):
        await asyncio.sleep(self.step_seconds)
        return next_check.run(check, snapshot)

    async def ask_infrastructure(self, question, logs):
        q = question.question.strip()

        def asks(pattern):
            return re.search(pattern, q, re.I)

        devices = {d.upper() for d in re.findall(r"(?<![A-Za-z])(?:SRV|SW|NA|CP)-\d{2}\b", q, re.I)}
        if not devices:
            for names, pattern in FAMILIES.items():
                if asks(pattern):
                    devices.update(names)
        places = {p.upper() for p in re.findall(r"(?<![A-Za-z])(?:DC|INC)-\d+\b", q, re.I)}
        failures = asks(r"error|fail|fault|problem|wrong|warning|שגיא|תקל|בעי|אזהר|כשל")
        found = [
            e
            for e in logs
            if (not devices or e.device in devices)
            and (not places or {e.datacenter_id, e.incident_id} & places)
            and (not failures or e.level != "info")
        ]
        sources = []
        if found:
            shown = found[:MAX_LOGS]
            entries = [e.model_dump() for e in shown]
            sources.append(Evidence(title="Logs", result={"entries": entries}))
            # Name what recurs, worst first. The entries themselves are the evidence.
            counts = {}
            for e in found:
                if e.level != "info":
                    counts[e.device] = counts.get(e.device, 0) + 1
            total = "1 log entry matches" if len(found) == 1 else f"{len(found)} log entries match"
            ans = f"{total}. "
            if len(found) > len(shown):
                ans = f"{total}. Showing the newest {len(shown)}. "
            if counts:
                worst = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
                ans += "Errors and warnings: " + ", ".join(f"{d} ({n})" for d, n in worst) + "."
            else:
                ans += "No errors or warnings among them."
            latest = found[0]
            ans += f"\nNewest: {latest.device} in {latest.datacenter_id}. {latest.message}."
        else:
            scope = ", ".join(sorted(devices | places)) or "this question"
            ans = f"No matching log entries for {scope}. The logs hold changes only, not steady readings."
        for doc in self.knowledge.search(Search(query=q[:500]))[:2]:
            sources.append(Evidence(title=doc.name, result=doc.model_dump()))
        return Answer(ans=ans, sources=sources)
