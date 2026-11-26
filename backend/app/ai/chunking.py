import hashlib
from typing import Dict, List, Tuple


def recursive_split(text: str, size: int = 900, overlap: int = 150) -> List[str]:
    """Recursively split text on paragraphs, lines, sentences, or spaces with overlap."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= size:
        return [cleaned]

    separators = ["\n\n", "\n", ". ", " "]
    pieces: List[str] = []
    start = 0
    n = len(cleaned)

    while start < n:
        end = min(start + size, n)
        if end < n:
            split_at = -1
            for sep in separators:
                candidate = cleaned.rfind(sep, start + max(1, size // 2), end)
                if candidate != -1:
                    split_at = candidate + len(sep)
                    break
            if split_at != -1 and split_at > start:
                end = split_at

        chunk = cleaned[start:end].strip()
        if chunk:
            pieces.append(chunk)

        if end >= n:
            break
        next_start = max(start + 1, end - overlap)
        start = next_start

    return pieces


def chunk_pages(
    pages: List[Tuple[int, str]], size: int = 900, overlap: int = 150
) -> List[Dict]:
    """Split per-page text into indexed chunks preserving page numbers and content hashes."""
    chunks: List[Dict] = []
    idx = 0
    for page_no, text in pages:
        for piece in recursive_split(text, size=size, overlap=overlap):
            content_hash = hashlib.sha256(piece.encode("utf-8")).hexdigest()
            chunks.append(
                {
                    "chunk_index": idx,
                    "page_number": page_no,
                    "text": piece,
                    "token_count": max(1, len(piece) // 4),
                    "content_hash": content_hash,
                }
            )
            idx += 1
    return chunks
