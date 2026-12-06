"""Curated card images named after a catalog row (dinosaur and tool cards): matching files to
names, their media URLs, upload settings and the latest version of each name.

`dinosaur_images.sync` and `tool_images.sync` are one `NamedCardImages` each.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from app.features.media.application.curated_images.common import (
    remote_curated_image_exists,
    resolve_local_source_dir_for_sync,
    scan_local_image_files,
    upload_curated_image_to_railway,
)
from app.features.media.application.curated_images.versions import (
    ORIGINAL_VERSION,
    VersionedImageFile,
    build_versioned_media_url,
    latest_version_with_stem,
    migrate_flat_images_to_v1,
    resolve_versioned_image_path,
    scan_versioned_image_files,
)


@dataclass(frozen=True)
class NamedImageMatch:
    path: Path
    filename: str  # canonical basename
    relative_path: str  # e.g. v1/Orbit Survey.png
    version: str
    name: str  # the catalog row's name


@dataclass(frozen=True)
class NamedCardImages:
    plural: str  # "dinosaurs": media folder and images/ subfolder
    upload_slug: str  # "dinosaur": /api/v1/admin/<slug>-images
    header_word: str  # "Dinosaur": X-<word>-Image-Sync-Key
    env_prefix: str  # "DINOSAUR": <PREFIX>_IMAGE_SYNC_SECRET, <PREFIX>_IMAGES_SOURCE_DIR
    prompt_template: Callable[[], str]
    match_type: type[NamedImageMatch] = NamedImageMatch

    @property
    def media_path(self) -> str:
        return f"/media/{self.plural}/"

    def build_url(self, public_base_url: str, filename: str, *, version: str | None = None) -> str:
        return build_versioned_media_url(public_base_url, self.media_path, filename, content_version=version)

    def is_curated_url(self, url: str | None) -> bool:
        return bool(url) and self.media_path in url

    def match_files(
        self, files: list[Path] | list[VersionedImageFile], names: set[str]
    ) -> tuple[list[NamedImageMatch], list[Path]]:
        """Return (matched, unmatched); a file stem matches a name case-insensitively."""
        names_by_lower = {name.lower(): name for name in names}
        matched: list[NamedImageMatch] = []
        unmatched: list[Path] = []
        seen: set[tuple[str, str]] = set()
        for item in files:
            if isinstance(item, VersionedImageFile):
                path, stem, version_name = item.path, Path(item.filename).stem, item.version
            else:
                path, stem, version_name = item, item.stem, "flat"
            canonical = names_by_lower.get(stem.lower())
            seen_key = (canonical.lower(), version_name) if canonical else None
            if canonical is None or seen_key in seen:
                unmatched.append(path)
                continue
            filename = f"{canonical}{path.suffix.lower()}"
            relative_path = f"{version_name}/{filename}" if version_name and version_name != "flat" else filename
            matched.append(self.match_type(path, filename, relative_path, version_name, canonical))
            seen.add(seen_key)
        return matched, unmatched

    def remote_exists(self, *, public_base_url: str, filename: str) -> bool:
        return remote_curated_image_exists(
            public_base_url=public_base_url, curated_media_path=self.media_path, filename=filename
        )

    def upload(
        self, *, local_path: Path, remote_filename: str, public_base_url: str, sync_secret: str, dry_run: bool = False
    ) -> None:
        upload_curated_image_to_railway(
            local_path=local_path,
            remote_filename=remote_filename,
            public_base_url=public_base_url,
            sync_secret=sync_secret,
            admin_upload_path=f"/api/v1/admin/{self.upload_slug}-images",
            sync_header_name=f"X-{self.header_word}-Image-Sync-Key",
            sync_secret_env_var=f"{self.env_prefix}_IMAGE_SYNC_SECRET",
            dry_run=dry_run,
        )

    def source_dir(self) -> Path:
        return resolve_local_source_dir_for_sync(
            source_env_var=f"{self.env_prefix}_IMAGES_SOURCE_DIR", default_repo_subdir=f"images/{self.plural}"
        )

    def prepare_source(self) -> Path:
        root = self.source_dir()
        migrate_flat_images_to_v1(root, default_prompt=self.prompt_template())
        return root

    def collect_matches(self, names: set[str]) -> tuple[list[NamedImageMatch], list[Path]]:
        root = self.prepare_source()
        versioned = scan_versioned_image_files(root)
        return self.match_files(versioned or scan_local_image_files(root), names)

    def latest(self, name: str, root: Path | None = None) -> tuple[str, Path] | None:
        resolved = latest_version_with_stem(root or self.source_dir(), name, case_insensitive=True)
        if resolved is None:
            return None
        version, path = resolved
        return f"{version.name}/{name}{path.suffix.lower()}", path

    def catalog(self, name: str, root: Path | None = None) -> tuple[str, Path] | None:
        """Relative path for catalog cards — always the Original version when present."""
        resolved = resolve_versioned_image_path(
            root or self.source_dir(), name, version=ORIGINAL_VERSION, case_insensitive=True
        )
        if resolved is None:
            return None
        version, path = resolved
        return f"{version.name}/{name}{path.suffix.lower()}", path
