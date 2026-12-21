"""Documents become sections, and search returns the section a word is in."""

import httpx
import pytest
from fakes import scripted_embeddings
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, insert, select

from app.contracts.knowledge import Search
from app.core import dependencies
from app.core.database import database, metadata
from app.core.embeddings import EmbeddingError, Embeddings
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
    yield build(settings=cfg, db=db, embeddings=Embeddings(cfg))
    db.dispose()


def embedded(cfg, status=200):
    """A knowledge service with a key, and the embedding requests it sent."""
    embeddings, requests = scripted_embeddings(cfg, status)
    db = database(cfg)
    metadata.create_all(db)
    return build(settings=cfg, db=db, embeddings=embeddings), requests


def vectors(knowledge, document_id):
    with knowledge.db.connect() as c:
        return c.scalar(
            select(func.count())
            .where(sections.c.document_id == document_id)
            .where(sections.c.vector.is_not(None))
        )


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


def test_without_a_key_documents_are_split_and_not_embedded(knowledge):
    added = knowledge.upload("handoff.md", "global", HANDOFF)
    assert (added.sections, added.embedding) == (2, "not_embedded")
    assert knowledge.waiting() == []
    assert vectors(knowledge, added.id) == 0


def test_each_section_gets_a_vector(cfg):
    knowledge, requests = embedded(cfg)
    added = knowledge.upload("handoff.md", "global", HANDOFF)
    assert added.embedding == "pending"
    knowledge.embed(added.id)
    assert next(d for d in knowledge.list() if d.id == added.id).embedding == "ready"
    assert vectors(knowledge, added.id) == 2
    assert requests[-1]["model"] == "text-embedding-3-small"
    assert requests[-1]["input"][1].startswith("Optics\n\nCheck the transceiver")


def test_a_failed_embedding_keeps_the_document(cfg):
    knowledge, _ = embedded(cfg, status=503)
    added = knowledge.upload("handoff.md", "global", HANDOFF)
    knowledge.embed(added.id)
    stored = next(d for d in knowledge.list() if d.id == added.id)
    assert (stored.embedding, stored.sections) == ("failed", 2)
    assert vectors(knowledge, added.id) == 0
    # Retried at the next start.
    assert added.id in knowledge.waiting()


def test_upload_answers_before_the_vectors_are_made(cfg, monkeypatch):
    embeddings, _ = scripted_embeddings(cfg)
    monkeypatch.setattr(dependencies, "Embeddings", lambda _cfg: embeddings)
    with TestClient(create_app(cfg)) as client:
        # The starter documents are embedded at start, beside the server.
        client.app.state.embedding.join(timeout=10)
        docs = "/api/knowledge/documents"
        added = client.post(docs, files={"file": ("handoff.md", HANDOFF)}).json()
        assert added["embedding"] == "pending"
        states = {d["name"]: d["embedding"] for d in client.get(docs).json()}
    assert states == {
        "handoff.md": "ready",
        "runbook.md": "ready",
        "history.json": "ready",
        "mapping.csv": "ready",
    }


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (httpx.Response(401, json={}), "Set EMBEDDING_API_KEY"),
        (httpx.Response(500, text="secret-test-key echoed"), "refused the request"),
        (httpx.Response(200, json={"data": []}), "unreadable answer"),
        (httpx.ConnectError("down"), "unavailable"),
    ],
)
def test_embedding_failures_are_safe_to_show(cfg, answer, message):
    def respond(request):
        if isinstance(answer, Exception):
            raise answer
        return answer

    keyed = cfg.model_copy(update={"embedding_api_key": SecretStr("secret-test-key")})
    embeddings = Embeddings(keyed, transport=httpx.MockTransport(respond))
    with pytest.raises(EmbeddingError, match=message) as failure:
        embeddings.embed(["text"])
    assert "secret-test-key" not in str(failure.value)
