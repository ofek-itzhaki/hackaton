from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

# pending: vectors are being made. not_embedded: no key, so search matches words only.
EmbeddingState = Literal["pending", "ready", "failed", "not_embedded"]


class Document(BaseModel):
    id: str
    name: str
    scope: str
    size: int
    sections: int
    embedding: EmbeddingState


class Match(Document):
    excerpt: str
    # The passage the excerpt comes from, so an answer can cite it.
    section: str | None = None
    heading: str | None = None


class Section(BaseModel):
    """One passage of a document, as search and the model read it."""

    id: str
    heading: str | None = None
    content: str


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    scope: str = Field(default="global", max_length=60)


class KnowledgeProvider(Protocol):
    def seed(self) -> None:
        """Adds the missing starter documents. Runs at every start.

        The example runbook and history belong to the demo. Without it they are removed."""
        ...

    def list(self) -> list[Document]: ...
    def sections(self, document_id: str) -> list[Section]: ...
    def search(self, query: Search) -> list[Match]: ...
    def read(self, document_id: str, scope: str) -> str:
        """The whole text of a global document or of one in `scope`. NotFound otherwise."""
        ...

    def upload(self, name: str, scope: str, content: str) -> Document: ...
    def delete(self, document_id: str) -> None: ...

    def waiting(self) -> list[str]:
        """Marks the documents without vectors as pending and returns them, if a key is set."""
        ...

    def embed(self, document_id: str) -> None:
        """Stores a vector for each section. Marks the document ready, or failed."""
        ...
