import re
from uuid import uuid4

from sqlalchemy import Engine, delete, func, insert, select

from app.contracts.knowledge import Document, KnowledgeProvider, Match, Search
from app.core.config import Settings
from app.core.errors import NotFound
from app.data import folder
from app.modules.knowledge.models import documents


class KnowledgeService:
    def __init__(self, db):
        self.db = db

    def seed(self):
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

    def list(self):
        with self.db.connect() as c:
            rows = c.execute(
                select(
                    documents.c.id,
                    documents.c.name,
                    documents.c.scope,
                    func.length(documents.c.content).label("size"),
                ).order_by(documents.c.name)
            ).mappings()
            return [Document(**r) for r in rows]

    def upload(self, name, scope, content):
        key = uuid4().hex
        with self.db.begin() as c:
            c.execute(insert(documents).values(id=key, name=name, scope=scope, content=content))
        return Document(id=key, name=name, scope=scope, size=len(content))

    def delete(self, document_id):
        with self.db.begin() as c:
            if not c.execute(delete(documents).where(documents.c.id == document_id)).rowcount:
                raise NotFound(document_id)

    def search(self, query: Search):
        terms = set(re.findall(r"[\w-]{2,}", query.query.casefold()))
        if not terms:
            return []
        results = []
        with self.db.connect() as c:
            rows = c.execute(
                select(documents).where(documents.c.scope.in_(["global", query.scope]))
            ).mappings()
            for r in rows:
                body = r["content"]
                best = None
                for paragraph in body.split("\n\n"):
                    words = set(re.findall(r"[\w-]{2,}", paragraph.casefold()))
                    score = len(terms & words)
                    if score and (not best or best[0] < score):
                        term = sorted(terms & words)[0]
                        start = max(0, paragraph.casefold().find(term) - 70)
                        best = (score, paragraph[start : start + 480])
                if best:
                    results.append((best[0], Match(**r, size=len(body), excerpt=best[1])))
        return [m for _, m in sorted(results, key=lambda item: -item[0])[:5]]


def build(*, settings: Settings, db: Engine) -> KnowledgeProvider:
    return KnowledgeService(db)
