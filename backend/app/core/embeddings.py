"""Text to vectors, for search by meaning in the documents. The only embedding client.

if embeddings.configured:
    vectors = embeddings.embed(["first passage", "second passage"])   # one per text, in order
"""

import httpx

from app.core.config import Settings
from app.core.errors import Unavailable

URL = "https://api.openai.com/v1/embeddings"
# Texts per request. Keeps one request well below the provider's limit on tokens.
BATCH = 64
TIMEOUT_S = 20
NO_KEY = "No key for embeddings. Set EMBEDDING_API_KEY in .env"


class EmbeddingError(Unavailable):
    """No vectors. The message is safe to show."""


class Embeddings:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    @property
    def configured(self) -> bool:
        key = self.settings.embedding_api_key
        return bool(key and key.get_secret_value())

    def embed(self, texts: list[str]) -> list[list[float]]:
        key = self.settings.embedding_api_key
        if not self.configured or key is None:
            raise EmbeddingError(NO_KEY)
        headers = {"Authorization": f"Bearer {key.get_secret_value()}"}
        vectors: list[list[float]] = []
        with httpx.Client(transport=self.transport, timeout=TIMEOUT_S, headers=headers) as client:
            for start in range(0, len(texts), BATCH):
                vectors += self._request(client, texts[start : start + BATCH])
        return vectors

    def _request(self, client: httpx.Client, texts: list[str]) -> list[list[float]]:
        # Provider errors can quote the request. Keep them in the log, not in the response.
        try:
            response = client.post(
                URL, json={"model": self.settings.embedding_model, "input": texts}
            )
            response.raise_for_status()
            data = sorted(response.json()["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in data]
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 401:
                raise EmbeddingError(NO_KEY) from exc
            raise EmbeddingError("The embedding service refused the request") from exc
        except httpx.HTTPError as exc:
            raise EmbeddingError("The embedding service is unavailable") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise EmbeddingError("The embedding service sent an unreadable answer") from exc
        if len(vectors) != len(texts):
            raise EmbeddingError("The embedding service sent an unreadable answer")
        return vectors
