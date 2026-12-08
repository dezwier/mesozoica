"""Tests for album-grid WebP thumb generation and path helpers."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image as PILImage

from app.features.media.application.curated_images.album_thumb import (
    album_relative_path_for,
    derived_album_relative_paths,
    write_album_thumb,
)
from app.features.media.application.curated_images.versions import ORIGINAL_VERSION


def _rgb_png_bytes(width: int, height: int) -> bytes:
    img = PILImage.new("RGB", (width, height), color=(40, 80, 120))
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def test_album_relative_path_for():
    assert album_relative_path_for("Original/Tyrannosaurus.png") == (
        "Original/album/Tyrannosaurus.webp"
    )
    assert album_relative_path_for("Summer 26/foo.JPEG") == (
        "Summer 26/album/foo.webp"
    )


# The album grid lays out 3:4 thumbs at 384x512: the standard 512 px thumbnail of 3:4 card art.
ALBUM_MAX_WIDTH = 384
ALBUM_MAX_HEIGHT = 512


def test_album_thumb_caps_size(tmp_path: Path):
    source = tmp_path / "full.png"
    source.write_bytes(_rgb_png_bytes(1086, 1448))
    dest = tmp_path / "out.webp"
    write_album_thumb(source, dest)
    img = PILImage.open(dest)
    assert img.format == "WEBP"
    assert img.width <= ALBUM_MAX_WIDTH
    assert img.height <= ALBUM_MAX_HEIGHT
    # 3:4 portrait preserved within rounding.
    assert abs(img.width / img.height - 3 / 4) < 0.02


def test_write_album_thumb(tmp_path: Path):
    source = tmp_path / "full.png"
    source.write_bytes(_rgb_png_bytes(768, 1024))
    dest = tmp_path / "out.webp"
    write_album_thumb(source, dest)
    assert dest.is_file()
    img = PILImage.open(dest)
    assert img.format == "WEBP"
    assert img.width <= ALBUM_MAX_WIDTH


def test_ensure_local_album_thumb_writes_beside_full(tmp_path: Path):
    from app.features.media.application.curated_images.album_thumb import ensure_local_album_thumb

    version = tmp_path / "Original"
    version.mkdir()
    full = version / "Tyrannosaurus.png"
    full.write_bytes(_rgb_png_bytes(768, 1024))

    thumb = ensure_local_album_thumb(
        local_full_path=full,
        full_relative_path="Original/Tyrannosaurus.png",
    )
    assert thumb == version / "album" / "Tyrannosaurus.webp"
    assert thumb.is_file()
    img = PILImage.open(thumb)
    assert img.format == "WEBP"
    assert img.width <= ALBUM_MAX_WIDTH


def test_derived_album_relative_paths(tmp_path: Path):
    original = tmp_path / ORIGINAL_VERSION
    original.mkdir()
    (original / "A.png").write_bytes(b"x")
    (original / "B.webp").write_bytes(b"y")
    assert derived_album_relative_paths(tmp_path) == {
        "Original/album/A.webp",
        "Original/album/B.webp",
    }
