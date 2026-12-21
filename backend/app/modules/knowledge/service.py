from __future__ import annotations

import logging
import re
from pathlib import Path
from uuid import uuid4

import sqlite_vec
from sqlalchemy import Connection, Engine, delete, func, insert, select, update

from app.contracts.knowledge import Document, KnowledgeProvider, Match, Search
from app.core.config import Settings
from app.core.embeddings import EmbeddingError, Embeddings
from app.core.errors import NotFound
from app.data import folder
from app.modules.knowledge.models import documents, sections

HEADING = re.compile(r"^#{1,6}\s+(.+?)[\s#]*$")
FENCE = ("```", "~~~")
# The start of a section is what it is embedded by. Keeps a request within the model's input.
EMBEDDED_CHARS = 6000


def split(name: str, text: str) -> list[tuple[str | None, str]]:
    """Markdown by its headings, other files by paragraphs. Each part is (heading, text)."""
    if Path(name).suffix.lower() != ".md":
        return [(None, p.strip()) for p in re.split(r"\n\s*\n", text) if p.strip()]
    parts: list[tuple[str | None, list[str]]] = [(None, [])]
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(FENCE):
            fenced = not fenced
        heading = None if fenced else HEADING.match(line)
        if heading:
            parts.append((heading[1][:255], []))
        else:
            parts[-1][1].append(line)
    found = [(h, body) for h, lines in parts if (body := "\n".join(lines).strip())]
    # A file of headings alone still needs one passage to find.
    return found or [(None, text.strip())]


def _add_sections(conn: Connection, document_id: str, name: str, content: str) -> int:
    rows = [
        {
            "id": f"{document_id}:{position}",
            "document_id": document_id,
            "position": position,
            "heading": heading,
            "content": body,
        }
        for position, (heading, body) in enumerate(split(name, content))
    ]
    conn.execute(insert(sections), rows)
    return len(rows)


SECTION_COUNT = (
    select(func.count())
    .where(sections.c.document_id == documents.c.id)
    .correlate_except(sections)
    .scalar_subquery()
    .label("sections")
)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[\w-]{2,}", text.casefold()))


class KnowledgeService:
    def __init__(self, db: Engine, embeddings: Embeddings):
        self.db = db
        self.embeddings = embeddings

    def seed(self) -> None:
        with self.db.begin() as conn:
            for key, filename in [
                ("runbook", "runbook.md"),
                ("history", "history.json"),
                ("mapping", "mapping.csv"),
            ]:
                if not conn.scalar(select(documents.c.id).where(documents.c.id == key)):
                    conn.execute(
                        insert(documents).values(
                            id=key,
                            name=filename,
                            scope="global",
                            content=(folder / filename).read_text(),
                        )
                    )
            # Documents stored before sections existed are split once.
            unsplit = conn.execute(
                select(documents.c.id, documents.c.name, documents.c.content).where(
                    ~documents.c.id.in_(select(sections.c.document_id))
                )
            ).all()
            for row in unsplit:
                _add_sections(conn, row.id, row.name, row.content)

    def list(self) -> list[Document]:
        with self.db.connect() as c:
            rows = c.execute(
                select(
                    documents.c.id,
                    documents.c.name,
                    documents.c.scope,
                    func.length(documents.c.content).label("size"),
                    SECTION_COUNT,
                    documents.c.embedding,
                ).order_by(documents.c.name)
            ).mappings()
            return [Document(**r) for r in rows]

    def upload(self, name: str, scope: str, content: str) -> Document:
        key = uuid4().hex
        state = "pending" if self.embeddings.configured else "not_embedded"
        with self.db.begin() as c:
            c.execute(
                insert(documents).values(
                    id=key, name=name, scope=scope, content=content, embedding=state
                )
            )
            parts = _add_sections(c, key, name, content)
        return Document(
            id=key, name=name, scope=scope, size=len(content), sections=parts, embedding=state
        )

    def delete(self, document_id: str) -> None:
        with self.db.begin() as c:
            c.execute(delete(sections).where(sections.c.document_id == document_id))
            if not c.execute(delete(documents).where(documents.c.id == document_id)).rowcount:
                raise NotFound(document_id)

    def waiting(self) -> list[str]:
        unready = documents.c.embedding != "ready"
        with self.db.begin() as c:
            if not self.embeddings.configured:
                # Pending when the key was removed. Nothing will embed it now.
                stuck = documents.c.embedding == "pending"
                c.execute(update(documents).where(stuck).values(embedding="not_embedded"))
                return []
            ids = list(c.scalars(select(documents.c.id).where(unready)))
            c.execute(update(documents).where(unready).values(embedding="pending"))
        return ids

    def embed(self, document_id: str) -> None:
        with self.db.connect() as c:
            rows = c.execute(
                select(sections.c.id, sections.c.heading, sections.c.content)
                .where(sections.c.document_id == document_id)
                .order_by(sections.c.position)
            ).all()
        texts = [f"{r.heading or ''}\n\n{r.content}".strip()[:EMBEDDED_CHARS] for r in rows]
        try:
            vectors, state = self.embeddings.embed(texts), "ready"
        except EmbeddingError:
            logging.warning("Embedding document %s failed", document_id, exc_info=True)
            vectors, state = [None] * len(rows), "failed"
        # A document deleted meanwhile has no rows left to update.
        with self.db.begin() as c:
            for row, vector in zip(rows, vectors, strict=True):
                if vector is not None:
                    c.execute(
                        update(sections)
                        .where(sections.c.id == row.id)
                        .values(vector=sqlite_vec.serialize_float32(vector))
                    )
            c.execute(
                update(documents).where(documents.c.id == document_id).values(embedding=state)
            )

    def search(self, query: Search) -> list[Match]:
        terms = _words(query.query)
        if not terms:
            return []
        results = []
        with self.db.connect() as c:
            rows = c.execute(
                select(
                    documents.c.id,
                    documents.c.name,
                    documents.c.scope,
                    func.length(documents.c.content).label("size"),
                    SECTION_COUNT,
                    documents.c.embedding,
                    sections.c.id.label("section"),
                    sections.c.heading,
                    sections.c.content,
                )
                .join(sections, sections.c.document_id == documents.c.id)
                .where(documents.c.scope.in_(["global", query.scope]))
                .order_by(documents.c.name, sections.c.position)
            ).mappings()
            for r in rows:
                found = terms & _words(f"{r['heading'] or ''}\n{r['content']}")
                if not found:
                    continue
                body = r["content"]
                start = max(0, body.casefold().find(sorted(found)[0]) - 70)
                results.append((len(found), Match(**r, excerpt=body[start : start + 480])))
        return [m for _, m in sorted(results, key=lambda item: -item[0])[:5]]


def build(*, settings: Settings, db: Engine, embeddings: Embeddings) -> KnowledgeProvider:
    return KnowledgeService(db, embeddings)
