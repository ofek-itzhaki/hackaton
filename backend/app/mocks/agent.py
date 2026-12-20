import re

from app.contracts.agent import Answer, Evidence, Finding, Report
from app.contracts.knowledge import Search


class MockAgent:
    """Deterministic explanations of recorded measurements. Never calls a model."""

    def __init__(self, knowledge):
        self.knowledge = knowledge

    def report(self, incident, snapshot):
        ha = snapshot.gateway["CP-02"] == "down"
        point = snapshot.samples[1 if ha else 4]
        local = point.local_wait_ms > 0
        evidence = {c["tool"]: c["expected"] for c in snapshot.calls}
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
            "Redundancy lost, writes stable" if ha else "Writes slowed on one path",
            "Both probes report 5 ms. CP-01 is the only available gateway."
            if ha
            else f"SRV-01 took {point.probe_a_ms} ms to write to files-a. SRV-02 took {point.probe_b_ms} ms to reach the same volume. The first warning came 30 seconds earlier.",
            "servers_compare_writes",
            snapshot.hosts,
            "Is the other path a backup?",
            "The second probe is a comparison point. A successful write does not prove automatic failover.",
        )
        add(
            "The standby is unavailable" if ha else "Both gateways are healthy",
            "CP-01 is active. CP-02 is down and synchronization is unavailable."
            if ha
            else "CP-01 is active and CP-02 is synchronized in standby. Neither member changed roles.",
            "health_summary",
            snapshot.gateway,
            "Is standby a fault?",
            "Standby is normal. CP-02 is down, so it cannot take over."
            if ha
            else "No. One active and one synchronized standby member is expected.",
        )
        add(
            "The delay starts on SRV-01"
            if local
            else "Both switch paths are clean"
            if ha
            else "Errors concentrate on Eth1/7",
            "SRV-01 spent 235 ms waiting locally before sending the write. No new CRC errors were measured."
            if local
            else "No new CRC errors appeared on either switch."
            if ha
            else "SW-01 recorded 180 CRC errors in 30 seconds. LLDP connects Eth1/7 to NA-01 port e0c. SW-02 recorded none.",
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
            f"NetApp processing took {point.volume_ms} ms. Both interfaces stayed up.",
            "ontap_get",
            {"volume_ms": point.volume_ms},
            "Why check NetApp?",
            "The two servers share vol-files. Stable internal latency weakens the storage hypothesis.",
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
            "Notify the NOC. Check CP-02 and state synchronization before declaring redundancy restored."
            if ha
            else "Ask the server team to check CPU pressure and runnable tasks on SRV-01 before dispatching anyone."
            if local
            else "Page the network team. Compare optical readings at both ends. No physical cause has been confirmed.",
            "read_runbook",
            {
                "section": section if not local else None,
                "references": [r.model_dump() for r in refs if r.id != "history"],
            },
            "Do I need to travel?",
            "Start with remote checks. Arrange an on-site inspection only if hardware evidence warrants it.",
        )
        return Report(
            incident_id=incident.id,
            findings=findings,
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
                raise ValueError("Unknown sample")
            refs.insert(0, Evidence(title=f"sample +{at.t_s}s", result=at.model_dump()))
            ans = (
                f"At +{at.t_s} s · A {at.probe_a_ms} ms, B {at.probe_b_ms} ms. Incident review · "
                + ans
            )
        return Answer(ans=ans, sources=refs)
