"""Server-side citation validation, lexical overlap checks, structured answer finalization, and suggestion builder."""

import logging
import re
from typing import List, Optional, Sequence, Set, Tuple

import nh3

from app.schemas.public import PublicChatAction, Step, StructuredAnswer

logger = logging.getLogger("aicms.rag.grounding")

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "based", "are", "was",
    "were", "have", "has", "had", "not", "but", "what", "who", "how", "when",
    "where", "why", "which", "can", "will", "would", "could", "should", "into",
    "about", "they", "their", "them", "its", "also", "only", "more", "than",
}

KNOWN_ROUTES: Set[str] = {
    "/",
    "/articles",
    "/register",
    "/login",
    "/dashboard",
    "/content",
    "/content/new",
    "/approvals",
    "/knowledge",
    "/admin/users",
    "/activity",
    "/notifications",
    "/settings/notifications",
}

ROLE_ALLOWED_ROUTES = {
    "visitor": {"/", "/articles", "/register", "/login"},
    "user": {
        "/",
        "/articles",
        "/dashboard",
        "/content",
        "/content/new",
        "/knowledge",
        "/notifications",
        "/settings/notifications",
    },
    "editor": {
        "/",
        "/articles",
        "/dashboard",
        "/content",
        "/content/new",
        "/approvals",
        "/knowledge",
        "/notifications",
        "/settings/notifications",
    },
    "admin": KNOWN_ROUTES,
}

_LEAK_RE = re.compile(
    r"(?:sufficient_context|used_passages|citations|suggestions)\s*[:=].*",
    re.IGNORECASE,
)
_BARE_ROUTE_RE = re.compile(
    r"(?<![a-zA-Z0-9_/])/(?:register|login|dashboard|content/new|content|approvals|knowledge|admin/users|activity|articles|notifications|settings/notifications)\b"
)
_INLINE_NUM_RE = re.compile(r"^\s*\d+[.)]\s+")


def _clean_plain_text(text: str, *, strip_routes: bool = True) -> str:
    if not text:
        return ""
    cleaned = nh3.clean(text, tags=set())
    cleaned = _LEAK_RE.sub("", cleaned)
    cleaned = cleaned.replace("{", "").replace("}", "")
    cleaned = cleaned.replace("→", " to ")
    cleaned = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", cleaned)
    if strip_routes:
        cleaned = _BARE_ROUTE_RE.sub("", cleaned)
    cleaned = _INLINE_NUM_RE.sub("", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip(" \t\r\n-")


def is_valid_internal_href(href: Optional[str], role: str = "visitor") -> bool:
    if not href or not isinstance(href, str):
        return False
    h = href.strip()
    if not h.startswith("/") or h.startswith("//"):
        return False
    if h not in KNOWN_ROUTES:
        return False
    allowed = ROLE_ALLOWED_ROUTES.get(role, ROLE_ALLOWED_ROUTES["visitor"])
    return h in allowed


def validate_used_passages(
    used_passages: Sequence[int],
    num_chunks: int,
    sufficient_context: bool,
) -> Tuple[List[int], bool]:
    """Drop out-of-range passage indices, deduplicate, and downgrade if empty."""
    if not sufficient_context:
        return [], False
    valid: List[int] = []
    seen: Set[int] = set()
    for p in used_passages:
        if 1 <= p <= num_chunks and p not in seen:
            seen.add(p)
            valid.append(p)
    if not valid:
        return [], False
    return valid, True


def compute_lexical_overlap(answer: str, chunk_texts: Sequence[str]) -> float:
    """Compute fraction of content tokens in answer that appear in the cited chunks."""
    if not answer or not chunk_texts:
        return 0.0
    ctx_tokens = set(re.findall(r"[a-z0-9]{3,}", " ".join(chunk_texts).lower()))
    ans_tokens = [
        t for t in re.findall(r"[a-z0-9]{3,}", answer.lower())
        if t not in _STOPWORDS
    ]
    if not ans_tokens:
        return 1.0
    hits = sum(1 for t in ans_tokens if t in ctx_tokens)
    overlap = round(hits / len(ans_tokens), 3)
    if overlap < 0.15:
        logger.warning("Low lexical overlap (%.3f) between answer and cited chunks", overlap)
    return overlap


def render_legacy_answer(sa: StructuredAnswer) -> str:
    """Render a clean markdown fallback string with real newlines from a StructuredAnswer."""
    lines: List[str] = []
    if sa.headline:
        lines.append(sa.headline)
    if sa.flow:
        lines.append(" → ".join(sa.flow))
    if sa.steps:
        step_lines = []
        for idx, st in enumerate(sa.steps, start=1):
            title_part = f"[{st.title}]({st.href})" if st.href else st.title
            step_lines.append(f"{idx}. **{title_part}**: {st.detail}" if st.detail else f"{idx}. **{title_part}**")
        lines.append("\n".join(step_lines))
    if sa.points:
        lines.append("\n".join(f"- {pt}" for pt in sa.points))
    if sa.body:
        lines.append(sa.body)
    if sa.tip:
        lines.append(f"Tip: {sa.tip}")
    return "\n\n".join(part for part in lines if part).strip()


def finalize_answer(
    sa: StructuredAnswer,
    *,
    num_passages: int = 0,
    role: str = "visitor",
    skip_passage_check: bool = False,
    fallback_actions: Sequence[PublicChatAction] = (),
    fallback_suggestions: Sequence[str] = (),
) -> Tuple[StructuredAnswer, str]:
    """Validate, sanitize, role-filter, and render legacy markdown for a StructuredAnswer."""
    valid_passages = sa.used_passages
    sufficient = sa.sufficient_context

    if not skip_passage_check and num_passages > 0:
        valid_passages, sufficient = validate_used_passages(
            sa.used_passages, num_passages, sa.sufficient_context
        )

    kind = sa.kind
    if not sufficient:
        kind = "refusal"

    headline = _clean_plain_text(sa.headline) or (
        "I don't have enough information to answer that reliably."
        if not sufficient
        else "Here is what I found."
    )
    flow = [_clean_plain_text(f)[:40] for f in sa.flow[:6] if _clean_plain_text(f)]

    steps: List[Step] = []
    if sufficient:
        for st in sa.steps[:6]:
            t = _clean_plain_text(st.title)
            d = _clean_plain_text(st.detail)
            if not t:
                continue
            href = st.href.strip() if is_valid_internal_href(st.href, role=role) else None
            steps.append(Step(title=t[:80], detail=d[:220], href=href))

    points = [
        _clean_plain_text(p)[:220]
        for p in (sa.points[:5] if sufficient else [])
        if _clean_plain_text(p)
    ]
    body = _clean_plain_text(sa.body)[:400] if sufficient else ""
    tip = _clean_plain_text(sa.tip or "")[:200] if (sufficient and sa.tip) else None
    if tip == "":
        tip = None

    raw_actions = list(sa.actions) if sa.actions else list(fallback_actions)
    actions: List[PublicChatAction] = []
    seen_hrefs: Set[str] = set()
    if sufficient:
        for act in raw_actions:
            if is_valid_internal_href(act.href, role=role) and act.href not in seen_hrefs:
                seen_hrefs.add(act.href)
                lbl = _clean_plain_text(act.label)[:40]
                if lbl:
                    actions.append(PublicChatAction(label=lbl, href=act.href.strip()))

    raw_sug = list(sa.suggestions) if sa.suggestions else list(fallback_suggestions)
    suggestions: List[str] = []
    seen_sug: Set[str] = set()
    for s in raw_sug:
        cs = _clean_plain_text(s)[:100]
        if cs and cs.lower() not in seen_sug:
            seen_sug.add(cs.lower())
            suggestions.append(cs)
        if len(suggestions) >= 3:
            break

    finalized = StructuredAnswer(
        used_passages=valid_passages,
        sufficient_context=sufficient,
        kind=kind,
        headline=headline,
        flow=flow if sufficient else [],
        steps=steps,
        points=points,
        body=body,
        tip=tip,
        actions=actions,
        suggestions=suggestions,
    )
    legacy_markdown = render_legacy_answer(finalized)
    return finalized, legacy_markdown


def build_deterministic_suggestions(
    *,
    intent: str,
    asked_questions: Sequence[str],
    titles: Sequence[str] = (),
    kb_related: Sequence[str] = (),
    categories: Sequence[str] = (),
    limit: int = 3,
) -> List[str]:
    """Build follow-up suggestions without an LLM call, matching intent and excluding asked questions."""
    asked_set = {q.strip().lower() for q in asked_questions if q and q.strip()}
    candidates: List[str] = []

    if intent == "product_help":
        candidates.extend(kb_related)
        candidates.extend(["How does publishing work?", "What can I do as an author?"])
    elif intent in ("chitchat", "off_topic"):
        candidates.extend(["How does publishing work?", "What's new in the library?"])
    elif intent == "aggregate":
        for t in titles:
            candidates.append(f"Tell me about {t}")
        for c in categories:
            candidates.append(f"What articles are in {c}?")
    else:
        for t in titles:
            candidates.append(f"Summarize {t}")
            candidates.append(f"Key takeaways from {t}")

    out: List[str] = []
    seen: Set[str] = set()
    for c in candidates:
        norm = c.strip().lower()
        if not norm or norm in asked_set or norm in seen:
            continue
        seen.add(norm)
        out.append(c.strip())
        if len(out) >= limit:
            break
    return out
