from sqlalchemy import Column, ForeignKey, Integer, String, Table, Text

from app.core.database import metadata

documents = Table(
    "documents",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("name", String(255), nullable=False),
    Column("scope", String(60), nullable=False),
    Column("content", Text, nullable=False),
)

# The passages that search returns. Derived from the document, deleted with it.
sections = Table(
    "sections",
    metadata,
    Column("id", String(48), primary_key=True),
    Column("document_id", String(40), ForeignKey("documents.id"), nullable=False, index=True),
    Column("position", Integer, nullable=False),
    Column("heading", String(255)),
    Column("content", Text, nullable=False),
)
