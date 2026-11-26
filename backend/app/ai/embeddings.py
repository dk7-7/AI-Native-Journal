import asyncio
import logging
import math
from typing import List

from google.genai import types

from app.ai.gemini_client import _offline_embedding, gemini_client
from app.core.config import get_settings

logger = logging.getLogger("aicms.ai.embeddings")
settings = get_settings()


def normalize_vector(vec: List[float]) -> List[float]:
    """L2-normalize an embedding vector so cosine similarity behaves consistently."""
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


async def embed_texts(
    texts: List[str], task: str = "RETRIEVAL_DOCUMENT", batch_size: int = 64
) -> List[List[float]]:
    """Embed a list of texts in batches with Gemini task_type and L2 normalization."""
    if not texts:
        return []

    dim = settings.EMBEDDING_DIM
    out: List[List[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = [t[:4000] for t in texts[i : i + batch_size]]
        embedded_batch: List[List[float]] | None = None

        if gemini_client._client is not None:
            for attempt in range(3):
                try:
                    resp = await gemini_client._client.aio.models.embed_content(
                        model=settings.EMBEDDING_MODEL,
                        contents=batch,
                        config=types.EmbedContentConfig(
                            task_type=task,
                            output_dimensionality=dim,
                        ),
                    )
                    if resp.embeddings and len(resp.embeddings) == len(batch):
                        embedded_batch = [
                            normalize_vector(list(e.values)) for e in resp.embeddings
                        ]
                        break
                except Exception as exc:
                    logger.warning(
                        "Batch embedding attempt %d failed (%s): %s",
                        attempt + 1,
                        task,
                        exc,
                    )
                    await asyncio.sleep(0.5 * (attempt + 1))

        if embedded_batch is None:
            embedded_batch = [_offline_embedding(t, dim=dim) for t in batch]

        out.extend(embedded_batch)

    return out


async def embed_query(text: str) -> List[float]:
    """Embed a single search or Q&A query using RETRIEVAL_QUERY task type."""
    vectors = await embed_texts([text], task="RETRIEVAL_QUERY", batch_size=1)
    return vectors[0] if vectors else _offline_embedding(text, dim=settings.EMBEDDING_DIM)
