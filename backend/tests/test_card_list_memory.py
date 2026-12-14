"""Card lists stay cheap: no article text loaded, image hashes and folder listings cached.

A full-catalog fetch (the Tree of Dinosaurs reads 1,425 genera in three pages of 500)
used to load every Wikipedia article and read and hash every ~2 MB card picture, which
left the API holding gigabytes it never gave back.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from sqlmodel import Session

from app.features.media.application.curated_images import common
from app.features.media.application.curated_images.common import file_content_version
from app.features.media.application.curated_images.versions import find_image_in_version
from app.features.specimens.application.dinosaurs import list_dinosaurs
from tests.helpers.dinosaur_fixtures import seed_dinosaur_type


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sort": "name"},
        {"sort": "fossil_count"},
        {"sort": "random", "seed": "abc"},
        {"sort": "name", "length_m_min": 1.0, "length_m_max": 20.0},
    ],
)
def test_catalog_list_does_not_load_article_text(session: Session, kwargs):
    seed_dinosaur_type(
        session,
        name="Tyrannosaurus",
        wikipedia_page_id=30467,
        length="12 m",
        long_description="Tyrannosaurus is a genus of large theropod dinosaur." * 100,
        article="<p>html</p>" * 1000,
    )
    session.expunge_all()

    rows, total = list_dinosaurs(session, **kwargs)

    assert total == 1
    loaded = rows[0].dinosaur_type.__dict__
    assert "article" not in loaded
    assert "long_description" not in loaded
    assert loaded["name"] == "Tyrannosaurus"


def test_catalog_list_api_still_answers(client, session: Session):
    seed_dinosaur_type(
        session,
        name="Tyrannosaurus",
        wikipedia_page_id=30467,
        short_description="A towering apex predator.",
        article="<p>html</p>",
    )
    response = client.get("/api/v1/dinosaurs", params={"limit": 500})
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["name"] == "Tyrannosaurus"
    assert item["short_description"] == "A towering apex predator."


def test_file_content_version_reads_a_file_once(tmp_path: Path):
    image = tmp_path / "Tyrannosaurus.webp"
    image.write_bytes(b"first picture")
    expected = hashlib.md5(b"first picture").hexdigest()[:12]

    assert file_content_version(image) == expected
    hits = common._content_version.cache_info().hits
    assert file_content_version(image) == expected
    assert common._content_version.cache_info().hits == hits + 1


def test_file_content_version_follows_a_replaced_file(tmp_path: Path):
    image = tmp_path / "Tyrannosaurus.webp"
    image.write_bytes(b"first picture")
    first = file_content_version(image)

    # The media cache writes a .part file and swaps it in, as refresh_cache does.
    part = tmp_path / "Tyrannosaurus.webp.part"
    part.write_bytes(b"second picture")
    os.replace(part, image)

    assert first != file_content_version(image)
    assert file_content_version(image) == hashlib.md5(b"second picture").hexdigest()[:12]


def test_find_image_in_version_prefers_webp_and_folds_case(tmp_path: Path):
    folder = tmp_path / "Original"
    folder.mkdir()
    (folder / "Tyrannosaurus.png").write_bytes(b"png")
    (folder / "Tyrannosaurus.webp").write_bytes(b"webp")
    (folder / "album").mkdir()
    (folder / "notes.txt").write_text("not an image")

    assert find_image_in_version(folder, "Tyrannosaurus") == folder / "Tyrannosaurus.webp"
    assert find_image_in_version(folder, "tyrannosaurus") is None
    assert (
        find_image_in_version(folder, "tyrannosaurus", case_insensitive=True)
        == folder / "Tyrannosaurus.webp"
    )
    assert find_image_in_version(folder, "notes") is None
    assert find_image_in_version(folder, "album") is None
    assert find_image_in_version(tmp_path / "missing", "Tyrannosaurus") is None


def test_find_image_in_version_sees_added_and_removed_files(tmp_path: Path):
    folder = tmp_path / "Original"
    folder.mkdir()
    (folder / "Tyrannosaurus.webp").write_bytes(b"webp")
    assert find_image_in_version(folder, "Allosaurus") is None

    (folder / "Allosaurus.webp").write_bytes(b"webp")
    assert find_image_in_version(folder, "Allosaurus") == folder / "Allosaurus.webp"

    (folder / "Tyrannosaurus.webp").unlink()
    assert find_image_in_version(folder, "Tyrannosaurus") is None
