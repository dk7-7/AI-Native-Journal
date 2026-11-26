import base64
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import ValidationError

MAX_COVER_BYTES = 5 * 1024 * 1024  # 5 MB
MIN_WIDTH = 800
MIN_HEIGHT = 450
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
VARIANT_WIDTHS = (1600, 800, 400)


@dataclass
class ProcessedCover:
    variants: Dict[str, bytes]  # {"1600": bytes, "800": bytes, "400": bytes}
    width: int
    height: int
    blur_data_url: str


def _has_valid_magic_bytes(raw: bytes) -> bool:
    if len(raw) < 12:
        return False
    # JPEG
    if raw[:3] == b"\xff\xd8\xff":
        return True
    # PNG
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    # WebP (RIFF....WEBP)
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return True
    return False


def validate_and_process_cover(
    raw: bytes,
    filename: str | None,
    content_type: str | None,
) -> ProcessedCover:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            "Unsupported image format. Please upload a JPG, PNG, or WebP file."
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIMES:
        raise ValidationError(
            "Invalid image MIME type. Only JPG, PNG, and WebP images are allowed."
        )

    if len(raw) == 0:
        raise ValidationError("Uploaded image file is empty.")
    if len(raw) > MAX_COVER_BYTES:
        raise ValidationError("Cover image exceeds the 5 MB maximum file size.")

    if not _has_valid_magic_bytes(raw):
        raise ValidationError(
            "File signature does not match a valid JPG, PNG, or WebP image."
        )

    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Could not decode image. Please upload a valid JPG, PNG, or WebP.")

    if img.format not in {"JPEG", "PNG", "WEBP"}:
        raise ValidationError("Unsupported image format. Only JPG, PNG, and WebP are allowed.")

    # Auto-orient from EXIF before stripping all metadata
    img = ImageOps.exif_transpose(img)
    w, h = img.size
    if w < MIN_WIDTH or h < MIN_HEIGHT:
        raise ValidationError(
            f"Cover image is too small ({w}x{h}px). Minimum required size is {MIN_WIDTH}x{MIN_HEIGHT}px."
        )

    # Convert to clean RGB (strips EXIF, GPS, ICC comments, alpha)
    if img.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = bg
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Center-crop to 16:9
    target_ratio = 16 / 9
    cur_ratio = w / h
    if cur_ratio > target_ratio:
        new_w = int(round(h * target_ratio))
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    elif cur_ratio < target_ratio:
        new_h = int(round(w / target_ratio))
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))

    variants: Dict[str, bytes] = {}
    for target_w in VARIANT_WIDTHS:
        target_h = int(round(target_w * 9 / 16))
        resized = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="WEBP", quality=86, method=6)
        variants[str(target_w)] = buf.getvalue()

    # 16x9 tiny blur placeholder
    blur_img = img.resize((16, 9), Image.Resampling.BILINEAR)
    blur_buf = io.BytesIO()
    blur_img.save(blur_buf, format="WEBP", quality=45)
    blur_b64 = base64.b64encode(blur_buf.getvalue()).decode("ascii")

    return ProcessedCover(
        variants=variants,
        width=1600,
        height=900,
        blur_data_url=f"data:image/webp;base64,{blur_b64}",
    )


def build_cover_srcset(cover_image_url: Optional[str]) -> Dict[str, str]:
    if not cover_image_url:
        return {}
    m = re.search(r"-(1600|800|400)\.webp$", cover_image_url)
    if not m:
        return {"1600w": cover_image_url}
    base = cover_image_url[: m.start()]
    return {
        "1600w": f"{base}-1600.webp",
        "800w": f"{base}-800.webp",
        "400w": f"{base}-400.webp",
    }
