"""A report that solved the fault becomes a Knowledge document, so later reviews can find it."""

import pytest
from fakes import scripted_embeddings
from fastapi.testclient import TestClient

from app.contracts.knowledge import Search
from app.core import dependencies
from app.main import create_app

SOLVED = {"note": "Replaced the SW-01 cable to SRV-01. CRC errors stopped.", "cause": "Bad cable"}

pytestmark = pytest.mark.demo


def investigated(client, incident_id="INC-0043"):
    run = client.post("/api/investigations", json={"incident_id": incident_id}).json()
    assert client.get(f"/api/incidents/{incident_id}/report").json()["run_id"] == run["id"]
    return run["id"]


def test_a_solved_report_becomes_a_document_for_every_incident(cfg):
    with TestClient(create_app(cfg)) as client:
        run_id = investigated(client)
        added = client.post("/api/incidents/INC-0043/solved", json=SOLVED)
        assert added.status_code == 201
        document = added.json()
        assert document["scope"] == "global"
        assert run_id in document["name"]

        knowledge = client.app.state.services.knowledge
        # Another incident finds it, by component and by what fixed it.
        found = knowledge.search(Search(query="SW-01 cable CRC", scope="INC-0045"))
        assert document["id"] in [m.id for m in found]
        report = client.get("/api/incidents/INC-0043/report").json()
        assert report["confirmed_cause"] == "Bad cable"


def test_the_document_holds_the_evidence_and_no_answer_key(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        document = client.post("/api/incidents/INC-0043/solved", json=SOLVED).json()
        services = client.app.state.services
        incident = services.incidents.get("INC-0043")
        report = services.archive.latest("INC-0043").report
        content = _content(services, document["id"])
        assert "confirmed by a person" in content
        assert SOLVED["note"] in content and "Bad cable" in content
        assert report.findings[0].title in content
        assert incident.title not in content
        assert "scenario" not in content.casefold()
        # It suggests what to check. It does not prove the next fault is the same.
        assert "Compare the measurements" in content


def test_one_report_is_added_once(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        first = client.post("/api/incidents/INC-0043/solved", json=SOLVED)
        again = client.post("/api/incidents/INC-0043/solved", json=SOLVED)
        assert again.status_code == 200
        assert again.json()["id"] == first.json()["id"]
        knowledge = client.app.state.services.knowledge
        solved = [d for d in knowledge.list() if d.id == first.json()["id"]]
        assert len(solved) == 1


def test_only_an_investigated_incident_can_be_added(cfg):
    with TestClient(create_app(cfg)) as client:
        pending = client.post("/api/incidents/INC-0043/solved", json=SOLVED)
        assert pending.status_code == 422
        assert "Investigate" in pending.json()["detail"]
        assert client.post("/api/incidents/INC-9999/solved", json=SOLVED).status_code == 404
        investigated(client)
        blank = client.post("/api/incidents/INC-0043/solved", json={"note": "   "})
        assert blank.status_code == 422


def test_a_solved_document_is_embedded_after_the_response(cfg, monkeypatch):
    embeddings, _ = scripted_embeddings(cfg)
    monkeypatch.setattr(dependencies, "Embeddings", lambda _cfg: embeddings)
    with TestClient(create_app(cfg)) as client:
        client.app.state.embedding.join(timeout=10)
        investigated(client)
        added = client.post("/api/incidents/INC-0043/solved", json=SOLVED).json()
        assert added["embedding"] == "pending"
        listed = client.get("/api/knowledge/documents").json()
        assert next(d for d in listed if d["id"] == added["id"])["embedding"] == "ready"


def test_a_blank_cause_is_no_cause(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        added = client.post("/api/incidents/INC-0043/solved", json={"note": "Fixed", "cause": "  "})
        assert added.status_code == 201
        assert client.get("/api/incidents/INC-0043/report").json()["confirmed_cause"] is None
        content = _content(client.app.state.services, added.json()["id"])
        assert "Confirmed cause" not in content


def test_another_cause_for_an_added_report_is_refused(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        client.post("/api/incidents/INC-0043/solved", json=SOLVED)
        other = client.post("/api/incidents/INC-0043/solved", json={**SOLVED, "cause": "Bad port"})
        assert other.status_code == 422
        assert "Delete that document" in other.json()["detail"]
        report = client.get("/api/incidents/INC-0043/report").json()
        assert report["confirmed_cause"] == "Bad cable"
        # The same cause, or none, is a repeat and finds the first document.
        assert client.post("/api/incidents/INC-0043/solved", json=SOLVED).status_code == 200
        bare = client.post("/api/incidents/INC-0043/solved", json={"note": SOLVED["note"]})
        assert bare.status_code == 200


def _content(services, document_id):
    from sqlalchemy import select

    from app.modules.knowledge.models import documents

    with services.archive.db.connect() as c:
        return c.scalar(select(documents.c.content).where(documents.c.id == document_id))


ANOTHER_WAY = {
    "note": "Restarted the storage controller NA-01. Writes recovered.",
    "cause": "Storage controller hang",
    "report_helped": False,
}


def test_a_fault_solved_another_way_keeps_the_suspicion_apart_from_the_fix(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        added = client.post("/api/incidents/INC-0043/solved", json=ANOTHER_WAY)
        assert added.status_code == 201
        services = client.app.state.services
        report = services.archive.latest("INC-0043").report
        content = _content(services, added.json()["id"])
        assert "solved in another way than the report suggested" in content
        # The report's recommendation is what was not the fix, never what was followed.
        suspected = content.split("## What the report suspected, and was not the fix")[1]
        suspected = suspected.split("## How it was actually fixed")[0]
        assert report.findings[4].title in suspected and report.recovery in suspected
        assert report.findings[4].title not in content.split("## What the report suspected")[0]
        assert "The recommendation that was followed" not in content
        assert ANOTHER_WAY["note"] in content.split("## How it was actually fixed")[1]
        # The measurements stay: they are true even when the conclusion was not.
        assert report.findings[0].title in content.split("## What was measured")[1]
        assert "check what actually fixed it" in content
        assert client.get("/api/incidents/INC-0043/report").json()["confirmed_cause"] == (
            "Storage controller hang"
        )


def test_a_solved_report_still_says_its_recommendation_was_followed(cfg):
    with TestClient(create_app(cfg)) as client:
        investigated(client)
        document = client.post("/api/incidents/INC-0043/solved", json=SOLVED).json()
        content = _content(client.app.state.services, document["id"])
        assert "The recommendation that was followed" in content
        assert "was not the fix" not in content
