"""The bucket is the only stored copy; the media folders are its cache. /media/... can redirect there."""
import io
import os
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from lfd_media import MediaConfig, MediaStore

from app.core import media


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType, **extra):
        self.objects[Key] = (Body, datetime.now(timezone.utc))

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        return {"Contents": [{"Key": k, "LastModified": v[1]} for k, v in self.objects.items() if k.startswith(Prefix)],
                "IsTruncated": False}

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[Key][0])}


def _bucket(public_url=""):
    return MediaStore(MediaConfig(bucket="mesozoica-media", access_key_id="k", secret_access_key="s",
                                  public_url=public_url), client=FakeS3())


def _roots(tmp_path, monkeypatch):
    roots = {kind: tmp_path / kind for kind in ("dinosaurs", "fossils", "site-types", "tools", "users")}
    monkeypatch.setattr(media, "media_roots", lambda: roots)
    return roots


def test_writes_and_deletes_go_to_the_bucket_first(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    store = _bucket()
    monkeypatch.setattr(media, "_media", store)
    art = media.write_file(roots["dinosaurs"] / "v2" / "t-rex.webp", b"webp")
    assert store._client.objects["dinosaurs/v2/t-rex.webp"][0] == b"webp"
    assert art.read_bytes() == b"webp"

    assert media.delete_file(art) is True
    assert "dinosaurs/v2/t-rex.webp" not in store._client.objects
    assert not art.exists()


def test_failed_bucket_write_leaves_no_cached_file(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    store = _bucket()

    def refuse(**_):
        raise RuntimeError("R2 down")

    store._client.put_object = refuse
    monkeypatch.setattr(media, "_media", store)
    path = roots["users"] / "ada.jpg"
    with pytest.raises(RuntimeError):
        media.write_file(path, b"jpg")
    assert not path.exists()


def test_refresh_cache_matches_the_bucket(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    store = _bucket()
    monkeypatch.setattr(media, "_media", store)
    store.put("tools/Original/hammer.webp", b"hammer")
    store.put("tools/Original/meta.yaml", b"prompt: x")
    stale = roots["tools"] / "Original" / "gone.webp"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")
    os.utime(stale, (0, 0))

    counts = media.refresh_cache()
    assert counts == {"downloaded": 2, "kept": 0, "removed": 1, "failed": 0}
    assert (roots["tools"] / "Original" / "hammer.webp").read_bytes() == b"hammer"
    assert not stale.exists()
    assert media.refresh_cache()["downloaded"] == 0


def test_without_bucket_the_folders_are_the_store(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    monkeypatch.setattr(media, "_media", MediaStore(MediaConfig(local_dir=str(tmp_path / "unused"))))
    path = media.write_file(roots["tools"] / "a.webp", b"x")
    assert path.read_bytes() == b"x"
    assert media.refresh_cache() == {"downloaded": 0, "kept": 0, "removed": 0, "failed": 0}
    assert media.delete_file(path) is True
    assert not (tmp_path / "unused").exists()


def test_media_urls_redirect_once_public(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    (roots["fossils"]).mkdir()
    (roots["fossils"] / "f.webp").write_bytes(b"local")

    monkeypatch.setattr(media, "_media", _bucket())
    app = FastAPI()
    media.mount_media(app)
    assert TestClient(app).get("/media/fossils/f.webp").content == b"local"

    monkeypatch.setattr(media, "_media", _bucket("https://media-mesozoica.learnfromdata.ai"))
    app = FastAPI()
    media.mount_media(app)
    r = TestClient(app).get("/media/fossils/f.webp", follow_redirects=False)
    assert r.status_code == 301
    assert r.headers["location"] == "https://media-mesozoica.learnfromdata.ai/fossils/f.webp"


def _png(width=60, height=80) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (40, 80, 120)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.parametrize("public_url", ["", "https://media-mesozoica.learnfromdata.ai"])
def test_old_png_urls_redirect_to_the_stored_webp(tmp_path, monkeypatch, public_url):
    roots = _roots(tmp_path, monkeypatch)
    folder = roots["tools"] / "Original"
    folder.mkdir(parents=True)
    (folder / "Acid Bath.webp").write_bytes(b"webp")
    (folder / "Only Png.png").write_bytes(b"png")
    monkeypatch.setattr(media, "_media", _bucket(public_url))
    app = FastAPI()
    media.mount_media(app)
    client = TestClient(app)

    r = client.get("/media/tools/Original/Acid%20Bath.png?v=abc", follow_redirects=False)
    assert r.status_code == 301
    assert r.headers["location"] == "/media/tools/Original/Acid%20Bath.webp?v=abc"
    assert client.head("/media/tools/Original/Acid%20Bath.png", follow_redirects=False).status_code == 301
    if not public_url:
        served = client.get("/media/tools/Original/Acid%20Bath.png")
        assert served.content == b"webp" and served.headers["content-type"] == "image/webp"
        # A PNG that has no WebP is served as before.
        assert client.get("/media/tools/Original/Only%20Png.png").content == b"png"
    assert media.converted_media_path("/media/tools/Original/Missing.png") is None
    assert media.converted_media_path("/media/tools/../secrets.png") is None
    assert media.converted_media_path("/api/v1/tools/x.png") is None


def test_backfill_converts_repoints_and_deletes_in_a_second_run(tmp_path, monkeypatch):
    from PIL import Image

    from app.features.media.application import webp_backfill

    roots = _roots(tmp_path, monkeypatch)
    store = _bucket()
    monkeypatch.setattr(media, "_media", store)
    monkeypatch.setattr(webp_backfill, "media_roots", lambda: roots)
    monkeypatch.setattr(webp_backfill, "get_media", lambda: store)
    monkeypatch.setattr(webp_backfill, "write_file", media.write_file)
    monkeypatch.setattr(webp_backfill, "delete_file", media.delete_file)
    store.put("tools/Original/Acid Bath.png", _png())
    store.put("tools/Original/album/Acid Bath.webp", b"album")
    store.put("dinosaurs/Original/T rex.png", _png())  # no album thumb yet
    store.put("users/ada.jpg", _png())
    store.put("tools/Original/meta.yaml", b"prompt: x")

    dry, planned = webp_backfill.convert_bucket(dry_run=True, delete_originals=False)
    assert (dry.originals, dry.converted, dry.albums_written) == (3, 3, 1)
    assert set(store._client.objects) == {
        "tools/Original/Acid Bath.png", "tools/Original/album/Acid Bath.webp",
        "dinosaurs/Original/T rex.png", "users/ada.jpg", "tools/Original/meta.yaml",
    }

    summary, versions = webp_backfill.convert_bucket(dry_run=False, delete_originals=True)
    assert (summary.converted, summary.albums_written, summary.deleted, summary.kept_originals) == (3, 1, 0, 3)
    webp = store.get("tools/Original/Acid Bath.webp")
    assert Image.open(io.BytesIO(webp)).format == "WEBP"
    assert Image.open(io.BytesIO(store.get("dinosaurs/Original/album/T rex.webp"))).size == (60, 80)
    assert store.get("tools/Original/album/Acid Bath.webp") == b"album"  # kept
    assert versions["tools/Original/Acid Bath.webp"] == webp_backfill.content_version(webp)

    url = "https://api.example/media/tools/Original/Acid%20Bath.png?v=old"
    assert webp_backfill.converted_url(url, versions.get) == (
        f"https://api.example/media/tools/Original/Acid%20Bath.webp?v={versions['tools/Original/Acid Bath.webp']}"
    )
    assert webp_backfill.converted_url("/media/users/ada.jpg", versions.get) == "/media/users/ada.webp"
    assert webp_backfill.converted_url("https://upload.wikimedia.org/a/b.png", versions.get) is None
    assert webp_backfill.converted_url("/media/tools/Original/Gone.png?v=1", versions.get) is None

    again, _ = webp_backfill.convert_bucket(dry_run=False, delete_originals=True)
    assert (again.converted, again.already_webp, again.deleted) == (0, 3, 3)
    assert not any(key.endswith((".png", ".jpg")) for key in store._client.objects)
    assert "tools/Original/meta.yaml" in store._client.objects
