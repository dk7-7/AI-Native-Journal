import io
import logging
import re
from pathlib import Path
from typing import List, Tuple

from pypdf import PdfReader

from app.core.config import get_settings

logger = logging.getLogger("aicms.ai.extraction")
settings = get_settings()

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "application/octet-stream",
}
MAX_PAGES = 100


class ExtractionError(ValueError):
    """Raised when uploaded file validation or text extraction fails."""


def validate_upload(filename: str, mime_type: str, content: bytes) -> str:
    """Validate extension, MIME type, magic bytes, and size cap. Returns normalized extension."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ExtractionError(
            f"Unsupported file type '{ext}'. Allowed types: .pdf, .txt, .md."
        )

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) == 0:
        raise ExtractionError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise ExtractionError(
            f"File exceeds maximum size of {settings.MAX_UPLOAD_MB} MB."
        )

    normalized_mime = (mime_type or "").split(";")[0].strip().lower()
    if normalized_mime and normalized_mime not in ALLOWED_MIME_TYPES:
        raise ExtractionError(f"Unsupported MIME type '{normalized_mime}'.")

    if ext == ".pdf" and not content[:5] == b"%PDF-":
        raise ExtractionError("Invalid PDF file signature (magic bytes mismatch).")

    return ext


def clean_extracted_text(text: str) -> str:
    """Join hyphenated line breaks, fix word-per-line PDF breaks, and normalize whitespace."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"-\s*\n\s*", "", cleaned)
    # Strip spaces on each line and collapse blank-line-separated single words from PDFs
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.split("\n")]
    merged: List[str] = []
    for ln in lines:
        if not ln:
            if merged and merged[-1] != "":
                merged.append("")
            continue
        if merged and merged[-1] != "":
            prev = merged[-1]
            is_bullet = ln.startswith(("•", "-", "*", "▪", "◦")) or bool(re.match(r"^\d+[.)]\s", ln))
            is_heading = ln.isupper() and len(ln) >= 3
            prev_ends_sentence = prev.endswith((".", "!", "?", ":"))
            if not is_bullet and not is_heading and (not prev_ends_sentence or ln[0].islower()):
                merged[-1] = f"{prev} {ln}"
                continue
        elif len(merged) >= 2 and merged[-1] == "" and merged[-2]:
            prev = merged[-2]
            is_bullet = ln.startswith(("•", "-", "*", "▪", "◦")) or bool(re.match(r"^\d+[.)]\s", ln))
            is_heading = ln.isupper() and len(ln) >= 3
            prev_is_heading = prev.isupper() and len(prev) >= 3
            if (
                not is_bullet
                and not is_heading
                and not prev_is_heading
                and len(ln.split()) == 1
            ):
                merged.pop()  # remove spurious blank line between word-per-line PDF tokens
                merged[-1] = f"{prev} {ln}"
                continue
        merged.append(ln)

    result = "\n".join(merged)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()


def extract_pages(file_path: Path, ext: str) -> List[Tuple[int, str]]:
    """Extract cleaned text per page as (page_number, text) tuples."""
    if ext in {".txt", ".md"}:
        raw = file_path.read_bytes()
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw.decode("latin-1", errors="replace")
        cleaned = clean_extracted_text(decoded)
        if not cleaned:
            return []
        return [(1, cleaned)]

    if ext == ".pdf":
        reader = PdfReader(str(file_path))
        if len(reader.pages) > MAX_PAGES:
            raise ExtractionError(
                f"PDF exceeds maximum page limit of {MAX_PAGES} pages."
            )
        pages: List[Tuple[int, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            raw_text = page.extract_text() or ""
            cleaned = clean_extracted_text(raw_text)
            if cleaned:
                pages.append((idx, cleaned))
            else:
                logger.info(
                    "PDF page %d of %s yielded minimal text (scanned page).",
                    idx,
                    file_path.name,
                )
        return pages

    raise ExtractionError(f"Unsupported extension '{ext}'.")
