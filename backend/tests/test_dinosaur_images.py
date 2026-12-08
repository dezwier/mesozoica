"""Tests for curated dinosaur card images."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session

import app.core.config as config_module
from app.core.app_factory import create_app
from app.features.media.application.curated_images.common import (
    DEFAULT_PRODUCTION_BASE_URL,
    file_content_version,
    normalize_public_base_url,
    resolve_public_base_url_for_sync,
    scan_local_image_files,
)
from app.features.media.application.curated_images.named_cards import CardImages
from app.features.media.application.dinosaur_images.sync import CARDS
from app.features.specimens.models.dinosaur_type import DinosaurType

build_curated_image_url = CARDS.build_url
is_curated_image_url = CARDS.is_curated_url
match_image_files = CARDS.match_files
resolve_local_source_dir_for_sync = CARDS.source_dir
upload_file_to_railway = CARDS.upload



def _card_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (30, 40), "green").save(buffer, format="PNG")
    return buffer.getvalue()

def _stub_upload(monkeypatch, fake) -> None:
    monkeypatch.setattr(CardImages, "upload", lambda self, **kwargs: fake(**kwargs))


def _stub_meta_and_prune(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.features.media.application.curated_images.sync_run.sync_meta_and_prune_remote",
        lambda **kwargs: {
            "meta_uploaded": 0,
            "remote": 0,
            "kept": 0,
            "pruned": 0,
        },
    )
    monkeypatch.setattr(
        "app.features.media.application.curated_images.sync_run.sync_album_thumb_for_image",
        lambda **kwargs: False,
    )


def test_build_curated_image_url():
    assert (
        build_curated_image_url("https://example.com", "Tyrannosaurus.webp")
        == "https://example.com/media/dinosaurs/Tyrannosaurus.webp"
    )
    assert (
        build_curated_image_url(
            "https://example.com",
            "Original/Tyrannosaurus.webp",
            version="abc123",
        )
        == "https://example.com/media/dinosaurs/Original/Tyrannosaurus.webp?v=abc123"
    )


def test_file_content_version(tmp_path: Path):
    image = tmp_path / "Tyrannosaurus.webp"
    image.write_bytes(b"image-bytes")
    assert file_content_version(image) == "f9831439379c"


def test_is_curated_image_url():
    assert is_curated_image_url(
        "https://mesozoica-production.up.railway.app/media/dinosaurs/Original/Tyrannosaurus.webp"
    )
    assert not is_curated_image_url(
        "https://upload.wikimedia.org/wikipedia/commons/t-rex.jpg"
    )
    assert not is_curated_image_url(None)


def test_match_image_files_case_insensitive():
    files = [Path("triceratops.png")]
    matched, unmatched = match_image_files(files, {"Triceratops"})
    assert len(matched) == 1
    assert matched[0].dinosaur_name == "Triceratops"
    assert matched[0].filename == "Triceratops.png"
    assert unmatched == []


def test_match_image_files_exact_name():
    files = [
        Path("Tyrannosaurus.webp"),
        Path("Unknown.jpg"),
    ]
    matched, unmatched = match_image_files(files, {"Tyrannosaurus"})
    assert len(matched) == 1
    assert matched[0].dinosaur_name == "Tyrannosaurus"
    assert matched[0].filename == "Tyrannosaurus.webp"
    assert len(unmatched) == 1
    assert unmatched[0].name == "Unknown.jpg"


def test_scan_local_image_files(tmp_path: Path):
    (tmp_path / "Tyrannosaurus.webp").write_bytes(b"x")
    (tmp_path / "notes.txt").write_text("skip")
    (tmp_path / "Bad.gif").write_bytes(b"x")
    files = scan_local_image_files(tmp_path)
    assert [path.name for path in files] == ["Tyrannosaurus.webp"]


def test_normalize_public_base_url():
    assert normalize_public_base_url("https://example.com/") == "https://example.com"
    with pytest.raises(ValueError):
        normalize_public_base_url("")


def test_resolve_local_source_dir_for_sync_ignores_server_path(monkeypatch, tmp_path: Path):
    repo_images = tmp_path / "images/dinosaurs"
    repo_images.mkdir(parents=True)
    (repo_images / "Eoraptor.png").write_bytes(b"x")

    monkeypatch.setenv("DINOSAUR_IMAGES_DIR", "/data/images/dinosaurs")
    monkeypatch.setenv("DINOSAUR_IMAGES_SOURCE_DIR", str(repo_images))

    assert resolve_local_source_dir_for_sync() == repo_images.resolve()
    assert scan_local_image_files(resolve_local_source_dir_for_sync())


def test_resolve_public_base_url_for_sync_defaults_to_production(monkeypatch):
    monkeypatch.setattr(config_module.settings, "public_base_url", "http://127.0.0.1:8000")
    monkeypatch.delenv("RAILWAY_PUBLIC_DOMAIN", raising=False)
    assert resolve_public_base_url_for_sync() == DEFAULT_PRODUCTION_BASE_URL


def test_resolve_public_base_url_for_sync_uses_railway_domain(monkeypatch):
    monkeypatch.setattr(config_module.settings, "public_base_url", "http://127.0.0.1:8000")
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "mesozoica-production.up.railway.app")
    assert (
        resolve_public_base_url_for_sync()
        == "https://mesozoica-production.up.railway.app"
    )


def test_serves_curated_image_from_static_mount(tmp_path: Path, monkeypatch):
    images_dir = tmp_path / "images"
    original = images_dir / "Original"
    original.mkdir(parents=True)
    (original / "Tyrannosaurus.webp").write_bytes(b"fake-image")

    monkeypatch.setattr(config_module.settings, "dinosaur_images_dir", str(images_dir))

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/media/dinosaurs/Original/Tyrannosaurus.webp")

    assert response.status_code == 200
    assert response.content == b"fake-image"


def test_missing_curated_image_returns_404(tmp_path: Path, monkeypatch):
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    monkeypatch.setattr(config_module.settings, "dinosaur_images_dir", str(images_dir))

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/media/dinosaurs/Original/Missing.webp")

    assert response.status_code == 404


def test_upload_dinosaur_image_endpoint(tmp_path: Path, monkeypatch):
    images_dir = tmp_path / "images"
    monkeypatch.setattr(config_module.settings, "dinosaur_images_dir", str(images_dir))
    monkeypatch.setattr(config_module.settings, "dinosaur_image_sync_secret", "test-secret")

    app = create_app()
    with TestClient(app) as client:
        unauthorized = client.put(
            "/api/v1/admin/dinosaur-images/Original/Triceratops.png",
            content=b"image-bytes",
        )
        assert unauthorized.status_code == 401

        response = client.put(
            "/api/v1/admin/dinosaur-images/Original/Triceratops.png",
            content=_card_png(),
            headers={"X-Dinosaur-Image-Sync-Key": "test-secret"},
        )

    assert response.status_code == 204
    assert Image.open(images_dir / "Original" / "Triceratops.webp").format == "WEBP"


def test_upload_file_to_railway_dry_run(tmp_path: Path):
    local = tmp_path / "Tyrannosaurus.webp"
    local.write_bytes(b"x")
    upload_file_to_railway(
        local_path=local,
        remote_filename="Original/Tyrannosaurus.webp",
        public_base_url="https://example.com",
        sync_secret="",
        dry_run=True,
    )


def test_run_sync_skips_existing_remote_images(
    session: Session,
    tmp_path: Path,
    monkeypatch,
):
    from scripts import sync_images

    _stub_meta_and_prune(monkeypatch)
    images_dir = tmp_path / "images"
    original = images_dir / "Original"
    original.mkdir(parents=True)
    image_path = original / "Tyrannosaurus.webp"
    image_path.write_bytes(b"x")
    (original / "meta.yaml").write_text(
        "run_date: '2026-07-29T00:00:00+00:00'\nprompt: test\n",
        encoding="utf-8",
    )

    row = DinosaurType(
        name="Tyrannosaurus",
        wikipedia_page_id=1,
        wikipedia_title="Tyrannosaurus",
    )
    row.main_image_url = build_curated_image_url(
        "https://example.com",
        "Original/Tyrannosaurus.webp",
        version=file_content_version(image_path),
    )
    session.add(row)
    session.commit()

    monkeypatch.setattr(config_module.settings, "public_base_url", "https://example.com")
    monkeypatch.setenv("DINOSAUR_IMAGES_SOURCE_DIR", str(images_dir))
    upload_calls: list[str] = []

    def fake_upload(**kwargs):
        upload_calls.append(kwargs["remote_filename"])

    _stub_upload(monkeypatch, fake_upload)
    monkeypatch.setattr(
        "app.features.media.application.curated_images.common.head_remote_curated_image",
        lambda **kwargs: (True, image_path.stat().st_mtime + 60),
    )
    monkeypatch.setenv("ALLOW_LOCAL_CRON", "1")

    assert sync_images.run_sync("dinosaur", dry_run=False, overwrite=False) == 0
    assert upload_calls == []

    session.refresh(row)
    assert row.main_image_url == (
        "https://example.com/media/dinosaurs/Original/Tyrannosaurus.webp?v=9dd4e461268c"
    )


def test_run_sync_overwrite_uploads_existing_remote_images(
    session: Session,
    tmp_path: Path,
    monkeypatch,
):
    from scripts import sync_images

    _stub_meta_and_prune(monkeypatch)
    images_dir = tmp_path / "images"
    original = images_dir / "Original"
    original.mkdir(parents=True)
    (original / "Tyrannosaurus.webp").write_bytes(b"x")
    (original / "meta.yaml").write_text(
        "run_date: '2026-07-29T00:00:00+00:00'\nprompt: test\n",
        encoding="utf-8",
    )

    row = DinosaurType(
        name="Tyrannosaurus",
        wikipedia_page_id=1,
        wikipedia_title="Tyrannosaurus",
    )
    session.add(row)
    session.commit()

    monkeypatch.setattr(config_module.settings, "public_base_url", "https://example.com")
    monkeypatch.setenv("DINOSAUR_IMAGES_SOURCE_DIR", str(images_dir))
    upload_calls: list[str] = []

    def fake_upload(**kwargs):
        upload_calls.append(kwargs["remote_filename"])

    _stub_upload(monkeypatch, fake_upload)
    monkeypatch.setenv("ALLOW_LOCAL_CRON", "1")

    assert sync_images.run_sync("dinosaur", dry_run=False, overwrite=True) == 0
    assert upload_calls == ["Original/Tyrannosaurus.webp"]

    session.refresh(row)
    assert row.main_image_url == (
        "https://example.com/media/dinosaurs/Original/Tyrannosaurus.webp?v=9dd4e461268c"
    )


def test_run_sync_updates_main_image_url(
    session: Session,
    tmp_path: Path,
    monkeypatch,
):
    from scripts import sync_images

    _stub_meta_and_prune(monkeypatch)
    images_dir = tmp_path / "images"
    original = images_dir / "Original"
    original.mkdir(parents=True)
    (original / "Tyrannosaurus.webp").write_bytes(b"x")
    (original / "meta.yaml").write_text(
        "run_date: '2026-07-29T00:00:00+00:00'\nprompt: test\n",
        encoding="utf-8",
    )

    row = DinosaurType(
        name="Tyrannosaurus",
        wikipedia_page_id=1,
        wikipedia_title="Tyrannosaurus",
    )
    session.add(row)
    session.commit()

    monkeypatch.setattr(config_module.settings, "dinosaur_images_dir", str(images_dir))
    monkeypatch.setattr(config_module.settings, "public_base_url", "https://example.com")
    monkeypatch.setattr(config_module.settings, "dinosaur_image_sync_secret", "secret")
    monkeypatch.setenv("DINOSAUR_IMAGES_SOURCE_DIR", str(images_dir))
    _stub_upload(monkeypatch, lambda **kwargs: None)
    monkeypatch.setenv("ALLOW_LOCAL_CRON", "1")

    assert sync_images.run_sync("dinosaur", dry_run=False) == 0

    session.refresh(row)
    assert row.main_image_url == (
        "https://example.com/media/dinosaurs/Original/Tyrannosaurus.webp?v=9dd4e461268c"
    )


def test_run_sync_clears_curated_url_when_local_file_missing(
    session: Session,
    tmp_path: Path,
    monkeypatch,
):
    from scripts import sync_images

    _stub_meta_and_prune(monkeypatch)
    images_dir = tmp_path / "images"
    original = images_dir / "Original"
    original.mkdir(parents=True)
    (original / "Tyrannosaurus.webp").write_bytes(b"x")
    (original / "meta.yaml").write_text(
        "run_date: '2026-07-29T00:00:00+00:00'\nprompt: test\n",
        encoding="utf-8",
    )

    synced = DinosaurType(
        name="Tyrannosaurus",
        wikipedia_page_id=1,
        wikipedia_title="Tyrannosaurus",
    )
    stale = DinosaurType(
        name="Triceratops",
        wikipedia_page_id=2,
        wikipedia_title="Triceratops",
        main_image_url="https://example.com/media/dinosaurs/Original/Triceratops.webp?v=old",
    )
    session.add(synced)
    session.add(stale)
    session.commit()

    monkeypatch.setattr(config_module.settings, "public_base_url", "https://example.com")
    monkeypatch.setenv("DINOSAUR_IMAGES_SOURCE_DIR", str(images_dir))
    _stub_upload(monkeypatch, lambda **kwargs: None)
    monkeypatch.setenv("ALLOW_LOCAL_CRON", "1")

    assert sync_images.run_sync("dinosaur", dry_run=False) == 0

    session.refresh(synced)
    session.refresh(stale)
    assert synced.main_image_url == (
        "https://example.com/media/dinosaurs/Original/Tyrannosaurus.webp?v=9dd4e461268c"
    )
    assert stale.main_image_url is None
