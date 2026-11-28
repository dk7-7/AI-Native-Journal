import hashlib
import html
import re
from typing import Dict, List, Optional, Tuple


def recursive_split(text: str, size: int = 900, overlap: int = 150) -> List[str]:
    """Split text recursively using paragraph, newline, sentence, and space boundaries."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]

    separators = ["\n\n", "\n", ". ", " "]
    chunks: List[str] = []
    start = 0
    n = len(text)

    while start < n:
        end = min(start + size, n)
        if end < n:
            split_pos = -1
            for sep in separators:
                pos = text.rfind(sep, start + size // 2, end)
                if pos != -1:
                    split_pos = pos + len(sep)
                    break
            if split_pos != -1 and split_pos > start:
                end = split_pos

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= n:
            break
        next_start = end - overlap
        start = next_start if next_start > start else end

    return chunks


def _strip_tags(raw_html: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw_html)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _slugify_heading(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug[:100] or fallback)


_PAGE_NUM_RE = re.compile(r"^(?:page\s*\d+(?:\s*of\s*\d+)?|[-–—]?\s*\d{1,4}\s*[-–—]?)$", re.IGNORECASE)


def is_junk_chunk(piece: str) -> bool:
    """Filter out chunks under 40 chars or pure page-number / separator artifacts."""
    stripped = (piece or "").strip()
    if len(stripped) < 40:
        return True
    if _PAGE_NUM_RE.match(stripped):
        return True
    return False


def chunk_pages(
    pages: List[Tuple[int, str]],
    size: int = 1350,
    overlap: int = 100,
    doc_title: str = "",
) -> List[Dict]:
    """Convert extracted (page_number, text) pairs into deduplicated chunk dicts with contextual headers."""
    result: List[Dict] = []
    seen_hashes: set[str] = set()
    idx = 0
    for page_num, page_text in pages:
        pieces = recursive_split(page_text, size=size, overlap=overlap)
        for piece in pieces:
            if is_junk_chunk(piece):
                continue
            norm_key = re.sub(r"\s+", " ", piece.lower()).strip()
            content_hash = hashlib.sha256(norm_key.encode("utf-8")).hexdigest()
            if content_hash in seen_hashes:
                continue
            seen_hashes.add(content_hash)
            token_count = max(1, len(piece) // 4)
            heading = f"Page {page_num}"
            emb_text = f"{doc_title} › {heading}\n\n{piece}" if doc_title else piece
            result.append(
                {
                    "chunk_index": idx,
                    "page_number": page_num,
                    "section_id": f"p{page_num}",
                    "heading": heading,
                    "text": piece,
                    "embedding_text": emb_text,
                    "token_count": token_count,
                    "content_hash": content_hash,
                }
            )
            idx += 1
    return result


def chunk_article_html(
    title: str,
    body_html: str,
    summary: str = "",
    target_size: int = 1350,
    overlap: int = 150,
) -> List[Dict]:
    """Heading-aware HTML chunker (splits on h2/h3, 1200-1500 char target, contextual headers)."""
    heading_re = re.compile(r"<(h[23])[^>]*>(.*?)</\1>", re.IGNORECASE | re.DOTALL)
    parts: List[Tuple[str, str, str]] = []  # (section_id, heading_path, plain_text)

    h2_title = ""
    pos = 0
    sec_counter = 0

    intro_html = ""
    matches = list(heading_re.finditer(body_html or ""))
    if not matches:
        plain = _strip_tags(body_html or "")
        if summary:
            plain = f"{summary.strip()}\n\n{plain}".strip()
        if plain:
            parts.append(("sec-0", "Overview", plain))
    else:
        intro_html = body_html[: matches[0].start()]
        intro_plain = _strip_tags(intro_html)
        if summary or intro_plain:
            combined_intro = "\n\n".join(p for p in [summary.strip(), intro_plain] if p)
            if combined_intro:
                parts.append(("sec-0", "Overview", combined_intro))
                sec_counter += 1

        for i, m in enumerate(matches):
            tag = m.group(1).lower()
            h_text = _strip_tags(m.group(2))
            if tag == "h2":
                h2_title = h_text
                h_path = h_text
            else:
                h_path = f"{h2_title} › {h_text}" if h2_title else h_text

            next_start = matches[i + 1].start() if i + 1 < len(matches) else len(body_html)
            sec_html = body_html[m.end() : next_start]
            sec_plain = _strip_tags(sec_html)
            if sec_plain:
                sec_id = _slugify_heading(h_path, f"sec-{sec_counter}")
                parts.append((sec_id, h_path, sec_plain))
                sec_counter += 1

    result: List[Dict] = []
    idx = 0
    for sec_id, h_path, sec_text in parts:
        pieces = recursive_split(sec_text, size=target_size, overlap=overlap)
        for piece in pieces:
            token_count = max(1, len(piece) // 4)
            emb_text = f"{title} › {h_path}\n\n{piece}" if h_path else f"{title}\n\n{piece}"
            content_hash = hashlib.sha256(emb_text.encode("utf-8")).hexdigest()
            result.append(
                {
                    "chunk_index": idx,
                    "page_number": 1,
                    "section_id": sec_id,
                    "heading": h_path[:255],
                    "text": piece,
                    "embedding_text": emb_text,
                    "token_count": token_count,
                    "content_hash": content_hash,
                }
            )
            idx += 1
    return result
