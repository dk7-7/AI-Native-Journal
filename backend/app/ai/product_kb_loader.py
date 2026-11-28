import hashlib
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from app.ai.gemini_client import cosine_similarity, gemini_client

logger = logging.getLogger("aicms.product_kb")

KB_DIR = Path(__file__).resolve().parent / "product_kb"
KB_EMBEDDING_CACHE_PATH = Path(__file__).resolve().parents[2] / ".cache" / "product_kb_embeddings.json"


@dataclass
class ProductKBSection:
    slug: str
    title: str
    topics: List[str]
    roles: List[str]
    routes: List[str]
    related: List[str]
    body: str
    embedding: Optional[List[float]] = None


_KB_CACHE: Optional[List[ProductKBSection]] = None


def _parse_frontmatter(raw: str, slug: str) -> ProductKBSection:
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.DOTALL)
    meta: Dict[str, str] = {}
    body = raw.strip()
    if fm_match:
        fm_text, body = fm_match.group(1), fm_match.group(2).strip()
        for line in fm_text.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()

    def _split_csv(val: str) -> List[str]:
        return [x.strip() for x in val.split(",") if x.strip()]

    return ProductKBSection(
        slug=slug,
        title=meta.get("title", slug.replace("_", " ").title()),
        topics=[t.lower() for t in _split_csv(meta.get("topics", ""))],
        roles=[r.lower() for r in _split_csv(meta.get("roles", "visitor,user,editor,admin"))],
        routes=_split_csv(meta.get("routes", "")),
        related=_split_csv(meta.get("related", "")),
        body=body,
    )


def load_product_kb() -> List[ProductKBSection]:
    global _KB_CACHE
    if _KB_CACHE is not None:
        return _KB_CACHE

    sections: List[ProductKBSection] = []
    if KB_DIR.exists():
        for path in sorted(KB_DIR.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            sections.append(_parse_frontmatter(raw, path.stem))
    _KB_CACHE = sections
    return sections


def _keyword_score(query: str, section: ProductKBSection) -> float:
    q = query.lower()
    q_tokens = {w for w in re.findall(r"[a-z0-9_]+", q) if len(w) > 2}
    if not q_tokens:
        return 0.0

    score = 0.0
    title_lower = section.title.lower()
    body_lower = section.body.lower()

    for topic in section.topics:
        if topic in q:
            score += 0.45
        else:
            topic_words = set(re.findall(r"[a-z0-9_]+", topic))
            if topic_words & q_tokens:
                score += 0.2

    title_words = set(re.findall(r"[a-z0-9_]+", title_lower))
    score += 0.25 * (len(q_tokens & title_words) / max(1, len(q_tokens)))

    body_hits = sum(1 for tok in q_tokens if tok in body_lower)
    score += 0.30 * (body_hits / max(1, len(q_tokens)))
    return min(1.0, score)


def _compute_kb_digest(sections: List[ProductKBSection]) -> str:
    h = hashlib.sha256()
    for sec in sorted(sections, key=lambda s: s.slug):
        h.update(sec.slug.encode("utf-8"))
        h.update(sec.title.encode("utf-8"))
        h.update(",".join(sec.topics).encode("utf-8"))
        h.update(sec.body[:1200].encode("utf-8"))
    return h.hexdigest()


async def precompute_product_kb_embeddings() -> int:
    """Precompute and persist embeddings for all product KB sections at startup."""
    sections = load_product_kb()
    if not sections:
        return 0

    digest = _compute_kb_digest(sections)
    cached_vectors: Dict[str, List[float]] = {}
    if KB_EMBEDDING_CACHE_PATH.exists():
        try:
            payload = json.loads(KB_EMBEDDING_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and payload.get("digest") == digest:
                raw_vecs = payload.get("vectors") or {}
                if isinstance(raw_vecs, dict):
                    cached_vectors = raw_vecs
        except Exception as exc:
            logger.debug("Ignoring unreadable KB embedding cache: %s", exc)

    updated = False
    for sec in sections:
        if sec.embedding is None:
            if sec.slug in cached_vectors and isinstance(cached_vectors[sec.slug], list):
                sec.embedding = cached_vectors[sec.slug]
            else:
                blob = f"{sec.title}. {', '.join(sec.topics)}. {sec.body[:1200]}"
                sec.embedding = await gemini_client.embed_text(blob)
                cached_vectors[sec.slug] = sec.embedding
                updated = True

    if updated or not KB_EMBEDDING_CACHE_PATH.exists():
        try:
            KB_EMBEDDING_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            KB_EMBEDDING_CACHE_PATH.write_text(
                json.dumps({"digest": digest, "vectors": cached_vectors}),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug("Failed to persist KB embedding cache: %s", exc)
    return len(sections)


async def retrieve_product_kb(
    query: str, role: str = "visitor", k: int = 3
) -> List[ProductKBSection]:
    """Hybrid keyword + cached embedding retrieval over the product KB."""
    sections = load_product_kb()
    if not sections:
        return []

    q_vec = await gemini_client.embed_text(query)
    scored: List[tuple[float, ProductKBSection]] = []
    role_lower = (role or "visitor").lower()

    for sec in sections:
        if sec.embedding is None:
            blob = f"{sec.title}. {', '.join(sec.topics)}. {sec.body[:1200]}"
            sec.embedding = await gemini_client.embed_text(blob)
        vec_sim = cosine_similarity(q_vec, sec.embedding)
        kw_sim = _keyword_score(query, sec)
        role_boost = 0.04 if role_lower in sec.roles else 0.0
        combined = 0.50 * vec_sim + 0.50 * kw_sim + role_boost
        scored.append((combined, sec))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [sec for _, sec in scored[:k]]
