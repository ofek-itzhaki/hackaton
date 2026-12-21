"""Documents become sections, and search returns the section a word is in."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select

from app.contracts.knowledge import Search
from app.core.database import database, metadata
from app.main import create_app
from app.modules.knowledge.models import documents, sections
from app.modules.knowledge.service import build

HANDOFF = """# Handoff

Night shift notes for files-a.

## Optics

Check the transceiver on SW-01 Eth1/7 before anyone travels.
"""


@pytest.fixture
def knowledge(cfg):
    db = database(cfg)
    metadata.create_all(db)
    yield build(settings=cfg, db=db)
    db.dispose()


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as api:
        yield api


def test_search_returns_the_section_under_its_heading(client):
    docs = "/api/knowledge/documents"
    added = client.post(docs, files={"file": ("handoff.md", HANDOFF)}).json()
    assert added["sections"] == 2
    listed = next(d for d in client.get(docs).json() if d["id"] == added["id"])
    assert listed["sections"] == 2

    [match] = client.post("/api/knowledge/search", json={"query": "transceiver"}).json()
    assert match["heading"] == "Optics"
    assert match["section"] == added["id"] + ":1"
    assert match["excerpt"].startswith("Check the transceiver")
    assert "Night shift" not in match["excerpt"]

    assert client.delete(docs + "/" + added["id"]).status_code == 204
    assert client.post("/api/knowledge/search", json={"query": "transceiver"}).json() == []
    db = client.app.state.db
    with db.connect() as c:
        left = c.scalar(select(func.count()).where(sections.c.document_id == added["id"]))
    assert left == 0


def test_other_files_split_by_paragraph(knowledge):
    added = knowledge.upload("notes.txt", "global", "first zebra line\n\nsecond okapi line")
    assert added.sections == 2
    [match] = knowledge.search(Search(query="okapi"))
    assert match.heading is None
    assert match.excerpt == "second okapi line"


def test_headings_inside_code_are_text(knowledge):
    text = "# Steps\n\n```sh\n# restart the probe\nsystemctl restart probe\n```\n"
    assert knowledge.upload("steps.md", "global", text).sections == 1
    [match] = knowledge.search(Search(query="systemctl"))
    assert match.heading == "Steps"


def test_documents_stored_before_sections_are_split_at_start(knowledge, cfg):
    db = database(cfg)
    with db.begin() as c:
        c.execute(
            insert(documents).values(id="old", name="old.md", scope="global", content=HANDOFF)
        )
    knowledge.seed()
    old = next(d for d in knowledge.list() if d.id == "old")
    assert old.sections == 2
    runbook = next(d for d in knowledge.list() if d.id == "runbook")
    assert runbook.sections == 6
    db.dispose()
