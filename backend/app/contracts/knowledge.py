from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field


class Document(BaseModel):
    id: str
    name: str
    scope: str
    size: int
    sections: int


class Match(Document):
    excerpt: str
    # The passage the excerpt comes from, so an answer can cite it.
    section: str | None = None
    heading: str | None = None


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    scope: str = Field(default="global", max_length=60)


class KnowledgeProvider(Protocol):
    def seed(self) -> None:
        """Adds the missing starter documents. Runs at every start, in both modes."""
        ...

    def list(self) -> list[Document]: ...
    def search(self, query: Search) -> list[Match]: ...
    def upload(self, name: str, scope: str, content: str) -> Document: ...
    def delete(self, document_id: str) -> None: ...
