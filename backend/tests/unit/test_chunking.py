import pytest

from app.ai.chunking import chunk_pages, recursive_split
from app.ai.extraction import ExtractionError, clean_extracted_text, validate_upload


def test_clean_extracted_text_joins_hyphenation():
    raw = "This is a hyphen-\nated word   with\r\n\r\n\r\nextra spaces."
    cleaned = clean_extracted_text(raw)
    assert "This is a hyphenated word with\n\nextra spaces." == cleaned


def test_recursive_split_respects_size_and_overlap():
    text = ("Paragraph one sentence. " * 40) + "\n\n" + ("Paragraph two sentence. " * 40)
    pieces = recursive_split(text, size=300, overlap=50)
    assert len(pieces) > 1
    assert all(len(p) <= 305 for p in pieces)


def test_chunk_pages_preserves_page_numbers():
    pages = [
        (1, "First page content about renewable energy."),
        (2, "Second page content. " * 50),
    ]
    chunks = chunk_pages(pages, size=200, overlap=30)
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["chunk_index"] == 0
    assert any(c["page_number"] == 2 for c in chunks)
    assert all(c["content_hash"] for c in chunks)


def test_validate_upload_rejects_bad_extension_and_pdf_magic():
    with pytest.raises(ExtractionError):
        validate_upload("malware.exe", "application/octet-stream", b"hello")

    with pytest.raises(ExtractionError):
        validate_upload("fake.pdf", "application/pdf", b"not a real pdf")

    ext = validate_upload("notes.txt", "text/plain", b"Valid knowledge text")
    assert ext == ".txt"
