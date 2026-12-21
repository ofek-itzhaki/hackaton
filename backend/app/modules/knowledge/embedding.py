"""Vectors for new documents, made after the response so an upload returns at once.

upload -> router adds a task -> embed -> knowledge.embed per document -> ready or failed
At start, main.py hands it the documents that waited for a key or were interrupted.
"""

from app.contracts.knowledge import KnowledgeProvider


def embed(knowledge: KnowledgeProvider, document_ids: list[str]) -> None:
    for document_id in document_ids:
        knowledge.embed(document_id)
