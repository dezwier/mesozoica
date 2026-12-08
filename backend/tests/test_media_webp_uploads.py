"""Uploaded card art and profile photos are stored as the standard WebP (lfd_media.optimize)."""
import io

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from lfd_media import MediaConfig, MediaStore
from PIL import Image

from app.core import media
from app.features.accounts.application.user_images import profile_webp, user_image_url
from app.features.media.application.curated_images.admin_files import handle_upload
from app.features.media.application.curated_images.common import stored_image_name


def _png(width, height) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "green").save(buffer, format="PNG")
    return buffer.getvalue()


def test_stored_image_name():
    assert stored_image_name("Original/T rex.png") == "Original/T rex.webp"
    assert stored_image_name("Original/a.JPEG") == "Original/a.webp"
    assert stored_image_name("Original/album/a.webp") == "Original/album/a.webp"
    assert stored_image_name("Original/meta.yaml") == "Original/meta.yaml"


def test_admin_upload_stores_webp_and_replaces_the_png(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "_media", MediaStore(MediaConfig(local_dir=str(tmp_path / "unused"))))
    target = tmp_path / "tools"
    (target / "Original").mkdir(parents=True)
    (target / "Original" / "Hammer.png").write_bytes(b"old png")
    app = FastAPI()

    @app.put("/upload/{filepath:path}")
    async def upload(filepath: str, request: Request):
        return await handle_upload(filepath=filepath, request=request, target_dir=target)

    client = TestClient(app)
    assert client.put("/upload/Original/Hammer.png", content=_png(768, 1024)).status_code == 204
    stored = target / "Original" / "Hammer.webp"
    image = Image.open(stored)
    assert (image.format, image.size) == ("WEBP", (768, 1024))
    assert not (target / "Original" / "Hammer.png").exists()

    assert client.put("/upload/Original/meta.yaml", content=b"prompt: x").status_code == 204
    assert (target / "Original" / "meta.yaml").read_bytes() == b"prompt: x"
    assert client.put("/upload/Original/Broken.png", content=b"not an image").status_code == 400


def test_profile_photo_is_a_webp_thumbnail():
    data = profile_webp(_png(1200, 900))
    image = Image.open(io.BytesIO(data))
    assert (image.format, image.size) == ("WEBP", (512, 384))
    assert user_image_url("7-ab12cd34.webp") == "/media/users/7-ab12cd34.webp"
    with pytest.raises(ValueError):
        profile_webp(b"nope")


def test_backfill_repoints_only_converted_api_urls(session, monkeypatch):
    from app.features.media.application import webp_backfill
    from app.features.tools.models.tool_type import ToolType

    class Store:
        def list(self, prefix):
            return iter([("tools/Original/Old Hammer.webp", None)] if prefix == "tools/" else [])

        def get(self, key):
            return b"stored webp" if key == "tools/Original/Old Hammer.webp" else None

    monkeypatch.setattr(webp_backfill, "get_media", lambda: Store())
    rows = {
        "converted": ToolType(name="Acid Bath", category="1 field_survey", scientific_tool="acid", description="t",
                              rarity=1, main_image_url="https://api.example/media/tools/Original/Acid%20Bath.png?v=old"),
        "earlier": ToolType(name="Old Hammer", category="1 field_survey", scientific_tool="hammer", description="t",
                            rarity=1, main_image_url="https://api.example/media/tools/Original/Old%20Hammer.png?v=1"),
        "not converted": ToolType(name="Brush", category="1 field_survey", scientific_tool="brush", description="t",
                                  rarity=1, main_image_url="https://api.example/media/tools/Original/Brush.png?v=2"),
        "wikimedia": ToolType(name="Sieve", category="1 field_survey", scientific_tool="sieve", description="t",
                              rarity=1, main_image_url="https://upload.wikimedia.org/a/Sieve.png"),
    }
    for row in rows.values():
        session.add(row)
    session.commit()

    summary = webp_backfill.BackfillSummary()
    versions = {"tools/Original/Acid Bath.webp": "newhash"}
    webp_backfill.update_database_urls(session, versions, dry_run=False, summary=summary)
    for row in rows.values():
        session.refresh(row)
    assert rows["converted"].main_image_url == "https://api.example/media/tools/Original/Acid%20Bath.webp?v=newhash"
    expected_version = webp_backfill.content_version(b"stored webp")
    assert rows["earlier"].main_image_url == (
        f"https://api.example/media/tools/Original/Old%20Hammer.webp?v={expected_version}"
    )
    assert rows["not converted"].main_image_url.endswith("Brush.png?v=2")
    assert rows["wikimedia"].main_image_url == "https://upload.wikimedia.org/a/Sieve.png"
    assert summary.db_updated["tool_type"] == 2
    assert any("Brush.png" in line for line in summary.db_missing_webp)
