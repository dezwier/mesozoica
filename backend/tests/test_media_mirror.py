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
