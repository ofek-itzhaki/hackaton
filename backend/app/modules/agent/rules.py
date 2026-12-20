import asyncio
import re

from app.contracts.agent import Answer, Evidence, Finding, Report, Step
from app.contracts.knowledge import Search
from app.core.errors import InvalidInput

from . import next_check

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
        ha = snapshot.gateway["CP-02"] == "down"
        point = snapshot.samples[1 if ha else 4]
        local = point.local_wait_ms > 0
        evidence = {c["tool"]: c["result"] for c in snapshot.calls}
        findings = []

        def add(title, text, tool, fallback, question, answer):
            findings.append(
                Finding(
                    title=title,
                    text=text,
                    tool=tool,
                    result=evidence.get(tool, {"observed_at": point.observed_at, **fallback}),
                    question=question,
                    answer=answer,
                )
            )

        add(
            "Redundancy lost" if ha else "Writes slowed on one path",
            "Both servers write in 5 ms. CP-01 is the only gateway left."
            if ha
            else f"SRV-01 writes in {point.probe_a_ms} ms, SRV-02 in {point.probe_b_ms} ms. Same volume.",
            "servers_compare_writes",
            snapshot.hosts,
            "Is the other path a backup?",
            "No. It is a comparison point and does not prove failover.",
        )
        add(
            "The standby is unavailable" if ha else "Both gateways are healthy",
            "CP-02 is down. CP-01 carries the traffic."
            if ha
            else "CP-01 is active. CP-02 is in sync.",
            "health_summary",
            snapshot.gateway,
            "Is standby a fault?",
            "Standby is normal. CP-02 is down, so it cannot take over."
            if ha
            else "No. One active and one standby member is normal.",
        )
        add(
            "The delay starts on SRV-01"
            if local
            else "Both switch paths are clean"
            if ha
            else "Errors concentrate on Eth1/7",
            "SRV-01 waited 235 ms before sending the write. No new CRC errors."
            if local
            else "No new CRC errors on either switch."
            if ha
            else "SW-01 logged 180 CRC errors in 30 seconds on the link to NA-01. SW-02 logged none.",
            "get_nd_fabric_network_analytics",
            {"crc_delta": 0},
            "Is the cable faulty?",
            "No new port errors support a cable fault."
            if ha or local
            else "CRC errors implicate the link but cannot distinguish the cable, optics and ports.",
        )
        if local:
            findings[-1].result = {"switch": findings[-1].result, "host": snapshot.hosts["SRV-01"]}
        add(
            "Storage latency is steady",
            f"NetApp takes {point.volume_ms} ms. Both interfaces are up.",
            "ontap_get",
            {"volume_ms": point.volume_ms},
            "Why check NetApp?",
            "Both servers share its volume. Steady latency makes it an unlikely cause.",
        )
        section = 5 if ha else 3
        refs = self.knowledge.search(
            Search(query="יתירות" if ha else "שרת" if local else "אופטיקה", scope=incident.id)
        )
        add(
            "Restore the standby path"
            if ha
            else "Check the server first"
            if local
            else "Inspect the link remotely first",
            "Check CP-02 and its sync with the NOC."
            if ha
            else "Ask the server team to check CPU pressure on SRV-01."
            if local
            else "Compare optical readings at both ends. The physical cause is unconfirmed.",
            "read_runbook",
            {
                "section": section if not local else None,
                "references": [r.model_dump() for r in refs if r.id != "history"],
            },
            "Do I need to travel?",
            "Not yet. Start with remote checks.",
        )
        return Report(
            incident_id=incident.id,
            scenario=incident.scenario,
            findings=findings,
            next_check=next_check.choose(standby_down=ha, waits_locally=local),
            recovery="At +90 s, CP-02 returned to standby and synchronized."
            if ha
            else "At +210 s, three consecutive probes were healthy with no new CRC errors.",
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

        leads = 1 if snapshot.gateway["CP-02"] == "down" else 2
        if exact:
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
                ans = "I can compare gateway, network, host and storage evidence for this recorded incident."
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
                f"At +{at.t_s} s · A {at.probe_a_ms} ms, B {at.probe_b_ms} ms. Incident review · "
                + ans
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
