import asyncio
import re

from app.contracts.agent import Answer, Evidence, Finding, Report, Step
from app.contracts.knowledge import Search
from app.core.errors import InvalidInput
from app.core.samples import GATEWAYS, SWITCHES, incident_sample, new_errors, slow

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
)

THOUGHTS = [
    "Is it one server or both?",
    "Did a gateway fail over?",
    "Is the delay in the network or the server?",
    "Is the storage slow?",
    "What should we check first?",
]


class RulesAgent:
    """Explains a snapshot with fixed rules. Works offline and never calls a model."""

    def __init__(self, knowledge, step_seconds=0.0):
        self.knowledge = knowledge
        self.step_seconds = step_seconds

    async def investigate(self, incident, snapshot):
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
            findings[-1].result = {
                "switch": findings[-1].result,
                "host": snapshot.hosts.get("SRV-01", {}),
            }
        add(
            storage(snapshot, point),
            "ontap_get",
            {"volume_ms": point.volume_ms},
            "Why check NetApp?",
            "Both servers share its volume, but it was not measured here."
            if point.volume_ms is None
            else "Both servers share its volume. Slow storage would delay both."
            if slow(point.volume_ms)
            else "Both servers share its volume. Steady latency makes it an unlikely cause.",
        )
        section = 5 if ha else 3
        refs = self.knowledge.search(
            Search(query="יתירות" if ha else "שרת" if local else "אופטיקה", scope=incident.id)
        )
        add(
            decision(snapshot, ha, local, fault),
            "read_runbook",
            {
                "section": section if not local else None,
                "references": [r.model_dump() for r in refs if r.id != "history"],
            },
            "Do I need to travel?",
            "Not yet. Start with remote checks.",
        )
        missing = [f"{device} was not measured" for device in snapshot.missing]
        return Report(
            incident_id=incident.id,
            status="partial" if missing else "complete",
            scenario=incident.scenario,
            findings=findings,
            recovery=recovery(snapshot),
            missing=missing,
        )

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
