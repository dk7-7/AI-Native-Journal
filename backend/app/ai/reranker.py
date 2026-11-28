"""Optional Gemini flash-lite listwise reranker for top RRF candidates."""

import json
import logging
from typing import List

from pydantic import BaseModel

from app.ai.adk_agents import has_adk_credentials, run_genai_structured
from app.ai.thresholds import CALIBRATED_THRESHOLDS
from app.core.config import get_settings
from app.repositories.chunk_repo import RetrievedChunk

logger = logging.getLogger("aicms.reranker")
settings = get_settings()


class _RerankOutput(BaseModel):
    ordered_passages: List[int]


async def rerank_chunks(
    query: str,
    chunks: List[RetrievedChunk],
    top_k: int = 6,
) -> List[RetrievedChunk]:
    """Listwise rerank using gemini-3.1-flash-lite, skipped if disabled or top scores are clearly separated."""
    if len(chunks) <= 1:
        return chunks[:top_k]

    if not settings.ENABLE_RERANK or not has_adk_credentials():
        return chunks[:top_k]

    # Skip rerank when top RRF scores are already clearly separated
    if len(chunks) >= 2 and (chunks[0].score - chunks[1].score) >= CALIBRATED_THRESHOLDS.rerank_clear_margin:
        return chunks[:top_k]

    candidates = chunks[:12]
    passages_str = "\n".join(
        f"[{i}] ({c.title}): {c.text[:260]}"
        for i, c in enumerate(candidates, start=1)
    )
    try:
        raw, _ = await run_genai_structured(
            name="rag_listwise_reranker",
            instruction=(
                "Rank the numbered passages from most relevant to least relevant for answering "
                "the query. Return ONLY ordered_passages as 1-based integers."
            ),
            prompt=f"Query: {query}\n\nPassages:\n{passages_str}",
            output_schema=_RerankOutput,
            temperature=0.0,
            max_output_tokens=80,
            timeout=2.5,
            feature="rerank",
        )
        parsed = _RerankOutput.model_validate(json.loads(raw))
        seen = set()
        reordered: List[RetrievedChunk] = []
        for num in parsed.ordered_passages:
            if 1 <= num <= len(candidates) and num not in seen:
                seen.add(num)
                reordered.append(candidates[num - 1])
        for idx, c in enumerate(candidates, start=1):
            if idx not in seen:
                reordered.append(c)
        return reordered[:top_k]
    except Exception as exc:
        logger.debug("Listwise rerank skipped due to error: %s", exc)
        return chunks[:top_k]
