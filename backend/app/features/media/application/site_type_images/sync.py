"""Curated site-type card images, named ``{period}_{rock_type}``."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.features.media.application.curated_images.named_cards import CardImages
from app.features.media.application.curated_images.versions import (
    VersionedImageFile,
    latest_version_with_stem,
)
from app.features.sites.public import SiteType

CARDS = CardImages(plural="site-types", upload_slug="site-type", header_word="Site-Type", env_prefix="SITE_TYPE")
CURATED_MEDIA_PATH = CARDS.media_path


@dataclass(frozen=True)
class SiteTypeImageFileMatch:
    path: Path
    filename: str  # basename used for DB key matching
    relative_path: str  # e.g. Original/cretaceous_sandstone.png
    version: str
    site_type_id: int
    period: str
    rock_type: str


def site_type_image_key(*, period: str, rock_type: str) -> str:
    """Stable filename stem: ``{period}_{rock_type}`` (lowercase snake_case)."""
    period_key = period.strip().lower()
    rock_key = rock_type.strip().lower()
    rock_key = re.sub(r"[\s\-/]+", "_", rock_key)
    rock_key = re.sub(r"[^a-z0-9_]", "", rock_key)
    rock_key = re.sub(r"_+", "_", rock_key).strip("_")
    return f"{period_key}_{rock_key}"


def _sorted_site_types(site_types: list[SiteType]) -> list[SiteType]:
    return sorted(site_types, key=lambda row: (row.period, row.rock_type))


def _legacy_order_index(site_types: list[SiteType]) -> dict[int, SiteType]:
    """Map legacy numeric filename stems to site types by sorted (period, rock_type) order."""
    return {
        index: row
        for index, row in enumerate(_sorted_site_types(site_types), start=1)
    }


def _resolve_site_type_for_stem(
    stem: str,
    *,
    by_id: dict[int, SiteType],
    by_key: dict[str, SiteType],
    by_legacy_order: dict[int, SiteType],
) -> SiteType | None:
    lowered = stem.lower()
    if lowered in by_key:
        return by_key[lowered]
    try:
        numeric = int(stem)
    except ValueError:
        return None
    if numeric in by_id:
        return by_id[numeric]
    return by_legacy_order.get(numeric)


def match_image_files(
    files: list[Path] | list[VersionedImageFile],
    site_types: list[SiteType],
) -> tuple[list[SiteTypeImageFileMatch], list[Path]]:
    """Match local files by ``period_rocktype`` stem, with legacy numeric id fallback.

    Accepts either flat ``Path`` lists (tests/legacy) or ``VersionedImageFile`` lists.
    """
    by_id = {row.id: row for row in site_types if row.id is not None}
    by_key = {
        site_type_image_key(period=row.period, rock_type=row.rock_type): row
        for row in site_types
        if row.id is not None
    }
    by_legacy_order = _legacy_order_index(site_types)

    matched: list[SiteTypeImageFileMatch] = []
    unmatched: list[Path] = []
    seen: set[tuple[int, str]] = set()

    for item in files:
        if isinstance(item, VersionedImageFile):
            path = item.path
            stem = Path(item.filename).stem
            version_name = item.version
        else:
            path = item
            stem = path.stem
            version_name = ""

        site_type = _resolve_site_type_for_stem(
            stem,
            by_id=by_id,
            by_key=by_key,
            by_legacy_order=by_legacy_order,
        )
        if site_type is None or site_type.id is None:
            unmatched.append(path)
            continue

        key = site_type_image_key(period=site_type.period, rock_type=site_type.rock_type)
        filename = f"{key}{path.suffix.lower()}"
        if isinstance(item, VersionedImageFile):
            relative_path = f"{item.version}/{filename}"
            version_name = item.version
        else:
            relative_path = filename

        seen_key = (site_type.id, version_name or "flat")
        if seen_key in seen:
            unmatched.append(path)
            continue

        matched.append(
            SiteTypeImageFileMatch(
                path=path,
                filename=filename,
                relative_path=relative_path,
                version=version_name or "flat",
                site_type_id=site_type.id,
                period=site_type.period,
                rock_type=site_type.rock_type,
            )
        )
        seen.add(seen_key)

    return matched, unmatched


def collect_versioned_matches(
    site_types: list[SiteType],
) -> tuple[list[SiteTypeImageFileMatch], list[Path]]:
    return match_image_files(CARDS.scan(CARDS.source_dir()), site_types)


def latest_relative_path_for_site_type(
    *,
    period: str,
    rock_type: str,
    root: Path | None = None,
) -> tuple[str, Path] | None:
    source = root or CARDS.source_dir()
    stem = site_type_image_key(period=period, rock_type=rock_type)
    resolved = latest_version_with_stem(source, stem, case_insensitive=False)
    if resolved is None:
        return None
    version, path = resolved
    return f"{version.name}/{stem}{path.suffix.lower()}", path
