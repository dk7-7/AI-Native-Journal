import io
from pathlib import Path

import pytest
from httpx import AsyncClient
from PIL import Image

from app.api.v1.public import limiter
from app.core.config import get_settings
from app.services.cover_storage import LocalCoverStorage, get_cover_storage


@pytest.fixture(autouse=True)
def _reset_rate_limiter_and_tmp_storage(tmp_path: Path, monkeypatch):
    limiter._storage.reset()
    covers_dir = tmp_path / "covers"
    covers_dir.mkdir(parents=True, exist_ok=True)
    storage = LocalCoverStorage(covers_dir=covers_dir)
    monkeypatch.setattr("app.services.content_service.get_cover_storage", lambda: storage)
    monkeypatch.setattr("app.services.cover_storage.get_cover_storage", lambda: storage)
    yield covers_dir


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


async def _create_draft(client: AsyncClient, token: str, title: str = "Cover Test Article") -> str:
    res = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": title,
            "summary": "A test summary for cover upload.",
            "body_html": "<p>Body content for testing cover images.</p>",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _make_image_bytes(
    fmt: str = "PNG",
    size: tuple[int, int] = (1200, 800),
    exif_bytes: bytes | None = None,
) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(111, 66, 34))
    save_kwargs = {"format": fmt}
    if exif_bytes and fmt.upper() == "JPEG":
        save_kwargs["exif"] = exif_bytes
    img.save(buf, **save_kwargs)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_cover_creates_variants_and_blur(client: AsyncClient, _reset_rate_limiter_and_tmp_storage: Path):
    token = await _login(client, "user@aicms.dev", "User12345!")
    content_id = await _create_draft(client, token)

    img_bytes = _make_image_bytes("PNG", (1200, 800))
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("hero.png", img_bytes, "image/png")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["cover_image_width"] == 1600
    assert data["cover_image_height"] == 900
    assert data["cover_image_blur"].startswith("data:image/webp;base64,")
    srcset = data["cover_image_srcset"]
    assert set(srcset.keys()) == {"1600w", "800w", "400w"}
    for url in srcset.values():
        filename = url.split("/")[-1]
        assert (_reset_rate_limiter_and_tmp_storage / filename).exists()


@pytest.mark.asyncio
async def test_upload_rejects_spoofed_svg_oversized_and_too_small(client: AsyncClient):
    token = await _login(client, "user@aicms.dev", "User12345!")
    content_id = await _create_draft(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    # Spoofed .exe as .jpg
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("evil.jpg", b"MZ\x90\x00\x03\x00\x00\x00fake-exe", "image/jpeg")},
    )
    assert res.status_code in (400, 422)

    # SVG rejected
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("vector.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "image/svg+xml")},
    )
    assert res.status_code in (400, 422)

    # Oversized > 5 MB
    big_bytes = b"\xff\xd8\xff\xe0" + (b"\x00" * (5 * 1024 * 1024 + 10))
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("huge.jpg", big_bytes, "image/jpeg")},
    )
    assert res.status_code in (400, 413, 422)

    # Too small (< 800x450)
    small_png = _make_image_bytes("PNG", (640, 360))
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("small.png", small_png, "image/png")},
    )
    assert res.status_code in (400, 422)


@pytest.mark.asyncio
async def test_non_author_editor_cannot_modify_cover(client: AsyncClient):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")
    content_id = await _create_draft(client, author_token)

    img_bytes = _make_image_bytes("PNG", (1000, 600))
    res = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers={"Authorization": f"Bearer {editor_token}"},
        files={"file": ("cover.png", img_bytes, "image/png")},
    )
    assert res.status_code == 403

    res = await client.delete(
        f"/api/v1/content/{content_id}/cover",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_replace_and_delete_cleanup_old_files(client: AsyncClient, _reset_rate_limiter_and_tmp_storage: Path):
    token = await _login(client, "user@aicms.dev", "User12345!")
    headers = {"Authorization": f"Bearer {token}"}
    content_id = await _create_draft(client, token)

    # First upload
    res1 = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("one.png", _make_image_bytes("PNG", (1000, 600)), "image/png")},
    )
    assert res1.status_code == 200
    old_files = [u.split("/")[-1] for u in res1.json()["cover_image_srcset"].values()]

    # Replace upload
    res2 = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers=headers,
        files={"file": ("two.png", _make_image_bytes("PNG", (1200, 700)), "image/png")},
    )
    assert res2.status_code == 200
    new_files = [u.split("/")[-1] for u in res2.json()["cover_image_srcset"].values()]

    for fname in old_files:
        assert not (_reset_rate_limiter_and_tmp_storage / fname).exists()
    for fname in new_files:
        assert (_reset_rate_limiter_and_tmp_storage / fname).exists()

    # Delete cover
    res3 = await client.delete(f"/api/v1/content/{content_id}/cover", headers=headers)
    assert res3.status_code == 200
    for fname in new_files:
        assert not (_reset_rate_limiter_and_tmp_storage / fname).exists()


@pytest.mark.asyncio
async def test_exif_gps_stripped_and_public_fields_present(client: AsyncClient, _reset_rate_limiter_and_tmp_storage: Path):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")
    content_id = await _create_draft(client, author_token, "Published Cover Article")

    # Build JPEG with EXIF metadata (including GPS IFD)
    exif = Image.Exif()
    exif[0x010E] = "Secret Camera Note"
    exif[0x010F] = "Canon"
    gps_ifd = exif.get_ifd(0x8825)
    gps_ifd[1] = "N"
    gps_ifd[2] = (37.0, 46.0, 0.0)
    jpg_with_exif = _make_image_bytes("JPEG", (1200, 800), exif_bytes=exif.tobytes())

    up = await client.post(
        f"/api/v1/content/{content_id}/cover",
        headers={"Authorization": f"Bearer {author_token}"},
        files={"file": ("gps.jpg", jpg_with_exif, "image/jpeg")},
    )
    assert up.status_code == 200, up.text
    srcset = up.json()["cover_image_srcset"]
    stored_path = _reset_rate_limiter_and_tmp_storage / srcset["1600w"].split("/")[-1]
    raw_disk = stored_path.read_bytes()
    assert raw_disk.startswith(b"AICMSENC1:")
    from app.core.crypto import decrypt_bytes
    with Image.open(io.BytesIO(decrypt_bytes(raw_disk))) as stored_img:
        assert len(stored_img.getexif()) == 0
        assert "exif" not in stored_img.info

    # Submit and approve
    sub = await client.post(
        f"/api/v1/content/{content_id}/submit",
        headers={"Authorization": f"Bearer {author_token}"},
    )
    assert sub.status_code == 200

    approvals = await client.get(
        "/api/v1/approvals?status=pending",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    approval_id = approvals.json()[0]["id"]
    app_res = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"reviewer_notes": "Looks good"},
    )
    assert app_res.status_code == 200

    # Publishing without alt text should be blocked
    pub_blocked = await client.post(
        f"/api/v1/content/{content_id}/publish",
        headers={"Authorization": f"Bearer {author_token}"},
    )
    assert pub_blocked.status_code in (400, 422)

    # Add alt text + credit and re-approve/publish
    patch = await client.patch(
        f"/api/v1/content/{content_id}",
        headers={"Authorization": f"Bearer {author_token}"},
        json={"cover_image_alt": "Warm espresso editorial cover", "cover_image_credit": "Studio Photo"},
    )
    assert patch.status_code == 200

    # If patch didn't reset approved (no body/title change) or if it did, ensure approved
    if patch.json()["status"] != "approved":
        await client.post(
            f"/api/v1/content/{content_id}/submit",
            headers={"Authorization": f"Bearer {author_token}"},
        )
        approvals = await client.get(
            "/api/v1/approvals?status=pending",
            headers={"Authorization": f"Bearer {editor_token}"},
        )
        approval_id = approvals.json()[0]["id"]
        await client.post(
            f"/api/v1/approvals/{approval_id}/approve",
            headers={"Authorization": f"Bearer {editor_token}"},
            json={"reviewer_notes": "Approved with alt"},
        )

    pub_ok = await client.post(
        f"/api/v1/content/{content_id}/publish",
        headers={"Authorization": f"Bearer {author_token}"},
    )
    assert pub_ok.status_code == 200
    slug = pub_ok.json()["slug"]

    # Public detail includes cover fields
    pub_detail = await client.get(f"/api/v1/public/articles/{slug}")
    assert pub_detail.status_code == 200
    article = pub_detail.json()
    assert article["cover_image_url"]
    assert article["cover_image_alt"] == "Warm espresso editorial cover"
    assert article["cover_image_credit"] == "Studio Photo"
    assert article["cover_image_width"] == 1600
    assert article["cover_image_height"] == 900
    assert article["cover_image_blur"].startswith("data:image/webp;base64,")
    assert set(article["cover_image_srcset"].keys()) == {"1600w", "800w", "400w"}
