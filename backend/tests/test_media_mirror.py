"""Volume files are mirrored to the media bucket and /media/... can redirect there."""
import io
from datetime import datetime, timezone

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


def test_mirror_and_sync(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    store = _bucket()
    monkeypatch.setattr(media, "_media", store)
    art = roots["dinosaurs"] / "v2" / "t-rex.webp"
    art.parent.mkdir(parents=True)
    art.write_bytes(b"webp")
    media.mirror_put(art)
    assert "dinosaurs/v2/t-rex.webp" in store._client.objects

    user = roots["users"] / "ada.jpg"
    user.parent.mkdir(parents=True)
    user.write_bytes(b"jpg")
    assert media.sync_to_bucket() == {"uploaded": 1, "kept": 1, "failed": 0}
    assert media.sync_to_bucket()["uploaded"] == 0

    media.mirror_delete(user)
    assert "users/ada.jpg" not in store._client.objects
    media.mirror_put(tmp_path / "elsewhere.txt")  # not a media folder: ignored


def test_without_bucket_nothing_is_mirrored(tmp_path, monkeypatch):
    roots = _roots(tmp_path, monkeypatch)
    monkeypatch.setattr(media, "_media", MediaStore(MediaConfig(local_dir=str(tmp_path / "unused"))))
    path = roots["tools"] / "a.webp"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"x")
    media.mirror_put(path)
    assert media.sync_to_bucket() == {"uploaded": 0, "kept": 0, "failed": 0}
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
