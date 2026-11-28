import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

from app.core.errors import ValidationError

MAX_MEDIA_BYTES = 10 * 1024 * 1024  # 10 MB
MIN_IMG_DIM = 16
MAX_IMG_DIM = 12000
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DOC_EXTENSIONS = {".pdf", ".txt"}
ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | DOC_EXTENSIONS
ALLOWED_MIMES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
    "text/plain",
}
THUMB_WIDTH = 400

_SAFE_EXIF_KEYS = {
    "Make",
    "Model",
    "DateTimeOriginal",
    "DateTime",
    "Software",
    "Orientation",
    "FocalLength",
    "ISOSpeedRatings",
    "ExposureTime",
    "FNumber",
}


@dataclass
class ProcessedMedia:
    kind: str  # "image" | "document"
    clean_bytes: bytes
    thumbnail_bytes: Optional[bytes]
    mime_type: str
    width: Optional[int]
    height: Optional[int]
    exif: Optional[Dict[str, Any]]
    dominant_colors: Optional[List[str]]


def _has_valid_magic_bytes(raw: bytes, ext: str) -> bool:
    if ext in {".jpg", ".jpeg"}:
        return len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".webp":
        return len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
    if ext == ".pdf":
        return len(raw) >= 5 and raw[:5] == b"%PDF-"
    if ext == ".txt":
        if len(raw) == 0 or b"\x00" in raw[:4096]:
            return False
        try:
            raw[:4096].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


def _extract_safe_exif(img: Image.Image) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    try:
        raw_exif = img.getexif()
        if not raw_exif:
            return out
        for tag_id, val in raw_exif.items():
            tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
            # Explicitly strip GPSInfo (34853) and any GPS-prefixed tag
            if tag_id == 34853 or "gps" in str(tag_name).lower():
                continue
            if tag_name in _SAFE_EXIF_KEYS:
                out[tag_name] = str(val)[:120]
    except Exception:
        pass
    return out


def _extract_dominant_colors(img: Image.Image, max_colors: int = 5) -> List[str]:
    try:
        small = img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
        quant = small.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT)
        palette = quant.getpalette() or []
        counts = sorted(quant.getcolors() or [], reverse=True)
        colors: List[str] = []
        for _, idx in counts[:max_colors]:
            base = idx * 3
            if base + 2 < len(palette):
                r, g, b = palette[base], palette[base + 1], palette[base + 2]
                colors.append(f"#{r:02x}{g:02x}{b:02x}")
        return colors
    except Exception:
        return []


def validate_and_process_media(
    raw: bytes,
    filename: Optional[str],
    content_type: Optional[str],
) -> ProcessedMedia:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            "Unsupported file type. Allowed: .jpg, .jpeg, .png, .webp, .pdf, .txt."
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIMES:
        raise ValidationError("Invalid MIME type for media upload.")

    if len(raw) == 0:
        raise ValidationError("Uploaded file is empty.")
    if len(raw) > MAX_MEDIA_BYTES:
        raise ValidationError("Media file exceeds the 10 MB maximum file size.")

    if not _has_valid_magic_bytes(raw, ext):
        raise ValidationError(
            f"File signature does not match {ext} format."
        )

    if ext in DOC_EXTENSIONS:
        resolved_mime = "application/pdf" if ext == ".pdf" else "text/plain"
        return ProcessedMedia(
            kind="document",
            clean_bytes=raw,
            thumbnail_bytes=None,
            mime_type=resolved_mime,
            width=None,
            height=None,
            exif=None,
            dominant_colors=None,
        )

    # Image validation + EXIF extraction (GPS stripped) + Pillow re-encode + 400w WebP thumb
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Could not decode image. Please upload a valid JPG, PNG, or WebP.")

    if img.format not in {"JPEG", "PNG", "WEBP"}:
        raise ValidationError("Unsupported image format. Only JPG, PNG, and WebP are allowed.")

    safe_exif = _extract_safe_exif(img)
    img = ImageOps.exif_transpose(img)
    w, h = img.size
    if w < MIN_IMG_DIM or h < MIN_IMG_DIM or w > MAX_IMG_DIM or h > MAX_IMG_DIM:
        raise ValidationError(
            f"Image dimensions {w}x{h}px are outside allowed bounds ({MIN_IMG_DIM}-{MAX_IMG_DIM}px)."
        )

    dominant_colors = _extract_dominant_colors(img)

    # Re-encode through Pillow to strip EXIF/GPS/embedded payloads
    if img.mode in ("RGBA", "LA", "P"):
        clean_mode = "RGBA" if ext in {".png", ".webp"} else "RGB"
        if clean_mode == "RGB":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
            img = bg
        else:
            img = img.convert("RGBA")
    elif img.mode != "RGB":
        img = img.convert("RGB")

    out_buf = io.BytesIO()
    if ext == ".png":
        img.save(out_buf, format="PNG", optimize=True)
        out_mime = "image/png"
    elif ext == ".webp":
        img.save(out_buf, format="WEBP", quality=88, method=6)
        out_mime = "image/webp"
    else:
        img.save(out_buf, format="JPEG", quality=90, optimize=True)
        out_mime = "image/jpeg"

    # Generate 400w WebP thumbnail
    thumb_w = min(THUMB_WIDTH, w)
    thumb_h = max(1, int(round(h * (thumb_w / w))))
    thumb_img = img.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    thumb_buf = io.BytesIO()
    thumb_img.save(thumb_buf, format="WEBP", quality=82, method=6)

    return ProcessedMedia(
        kind="image",
        clean_bytes=out_buf.getvalue(),
        thumbnail_bytes=thumb_buf.getvalue(),
        mime_type=out_mime,
        width=w,
        height=h,
        exif=safe_exif,
        dominant_colors=dominant_colors,
    )
