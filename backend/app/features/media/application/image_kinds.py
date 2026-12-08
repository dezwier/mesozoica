"""The four kinds of curated card image — dinosaur, fossil, site type, tool — in one registry.

A kind says which catalog rows still need a card (and in which order), how to prompt for
one, where its files live and how they sync to Railway. One function generates any kind
(`generate_images`, the `<name>_image_generate` jobs); the admin upload router
(`api_images.py`) and `scripts/sync_images.py KIND` read the same registry.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lfd_images import short_error
from sqlalchemy import func
from sqlmodel import Session, col, select

from app.core.config import settings
from app.features.ingestion.public import dino_name_match_clause
from app.features.media.application.curated_images.named_cards import CardImages
from app.features.media.application.curated_images.sync_run import CuratedImageKind
from app.features.media.application.curated_images.versions import (
    ensure_version_meta,
    require_generation_version,
    scan_versioned_image_files,
    version_dir,
)
from app.features.media.application.dinosaur_images.sync import CARDS as DINOSAUR_CARDS
from app.features.media.application.fossil_images.sync import CARDS as FOSSIL_CARDS
from app.features.media.application.fossil_images.sync import latest_relative_path_for_fossil
from app.features.media.application.fossil_images.sync import match_image_files as match_fossil_files
from app.features.media.application.site_type_images.sync import CARDS as SITE_TYPE_CARDS
from app.features.media.application.site_type_images.sync import (
    latest_relative_path_for_site_type,
    site_type_image_key,
)
from app.features.media.application.site_type_images.sync import match_image_files as match_site_type_files
from app.features.media.application.tool_images.sync import CARDS as TOOL_CARDS
from app.features.media.infrastructure.image_generation.article_text import extract_article_text
from app.features.media.infrastructure.image_generation.batch_types import (
    GENERATION_ATTEMPTS,
    INTER_GENERATION_DELAY_SECONDS,
    GenerateCounters,
    GenerateSummary,
)
from app.features.media.infrastructure.image_generation.fossil_json import fossil_to_image_prompt_dict
from app.features.media.infrastructure.image_generation.local_files import (
    has_local_image,
    output_png_path,
    scan_existing_stems,
)
from app.features.media.infrastructure.image_generation.prompting import (
    build_dinosaur_image_prompt,
    build_fossil_image_prompt,
    build_site_type_image_prompt,
    build_tool_image_prompt,
    dinosaur_image_prompt_template,
    fossil_image_prompt_template,
    site_type_image_prompt_template,
    tool_image_prompt_template,
)
from app.features.media.infrastructure.image_generation.runner import generate_with_retries
from app.models.dinosaur_type import DinosaurType
from app.models.fossil import Fossil
from app.models.site import Site
from app.models.site_type import SiteType
from app.models.tool_type import ToolType
from app.shared.data_sources import DATA_SOURCE_ARCHIVE


@dataclass(frozen=True)
class ImageCandidate:
    row: Any  # the catalog row: DinosaurType, Fossil, SiteType or ToolType
    stem: str  # file name of its card, without extension
    label: str  # how the job logs it
    prompt: Callable[[str], str | None]  # template -> prompt; None when there is nothing to draw from
    rank: int = 0  # what orders the kind: archive fossils, sites, or whether the dinosaur has a card
    legacy_stems: tuple[str, ...] = ()  # older file names that also count as an existing card


Selection = tuple[list[ImageCandidate], int]  # (candidates, skipped because a card exists)


@dataclass(frozen=True)
class ImageKind:
    name: str  # "site_type": job <name>_image_generate, settings <name>_image_sync_secret
    noun: str  # "site-type": in messages
    cards: CardImages
    prompt_template: Callable[[], str]
    # (session, *, output_dir, existing_stems, only) -> Selection; ``only`` limits the rows
    select: Callable[..., Selection]
    sync: CuratedImageKind
    case_insensitive: bool = False  # card names match rows regardless of case
    attempts: int = GENERATION_ATTEMPTS
    pause_after_image: float = 0.0  # seconds between generated images
    flat_to_original: bool = False  # admin upload: a bare file name goes into Original/

    @property
    def job_id(self) -> str:
        return f"{self.name}_image_generate"

    @property
    def sync_secret(self) -> str | None:
        return getattr(settings, f"{self.name}_image_sync_secret")

    @property
    def images_dir(self) -> Path:
        return getattr(settings, f"resolved_{self.name}_images_dir")

    def _stem_key(self, stem: str) -> str:
        return stem.lower() if self.case_insensitive else stem

    def has_image(self, output_dir: Path, stem: str, existing_stems: set[str]) -> bool:
        return has_local_image(
            output_dir, stem, existing_stems=existing_stems, case_insensitive=self.case_insensitive
        )


# -- dinosaurs: every dinosaur with an article, most archive fossils first ---------------------
def select_dinosaurs(
    session: Session, *, output_dir: Path, existing_stems: set[str], only: list[str] | None = None
) -> Selection:
    # Same ranking as catalog fossil_count sort: archive fossils only.
    stmt = (
        select(DinosaurType, DinosaurType.article, func.count(Fossil.id).label("fossil_count"))
        .outerjoin(
            Fossil,
            (Fossil.dinosaur_id == DinosaurType.id) & (col(Fossil.data_source) == DATA_SOURCE_ARCHIVE),
        )
        .where(col(DinosaurType.article).is_not(None))
        .where(col(DinosaurType.article) != "")
        .group_by(DinosaurType.id, DinosaurType.article)
        .order_by(func.count(Fossil.id).desc(), DinosaurType.name)
    )
    if only:
        stmt = stmt.where(dino_name_match_clause(only))
    skipped = 0
    candidates: list[ImageCandidate] = []
    for dinosaur, article, fossil_count in session.exec(stmt).all():
        if DINOSAUR.has_image(output_dir, dinosaur.name, existing_stems):
            skipped += 1
            continue
        candidates.append(
            ImageCandidate(
                row=dinosaur,
                stem=dinosaur.name,
                label=f'"{dinosaur.name}" (id={dinosaur.id}) fossils={int(fossil_count or 0)}',
                prompt=_dinosaur_prompt(dinosaur.name, article or ""),
                rank=int(fossil_count or 0),
            )
        )
    return candidates, skipped


def _dinosaur_prompt(name: str, article: str) -> Callable[[str], str | None]:
    def prompt(template: str) -> str | None:
        text = extract_article_text(article)
        return build_dinosaur_image_prompt(name, text, template=template) if text.strip() else None

    return prompt


# -- fossils: every LLM-enriched archive fossil, those whose dinosaur has a card first ---------
def select_fossils(
    session: Session,
    *,
    output_dir: Path,
    existing_stems: set[str],
    only: list[str] | None = None,
    dinosaur_image_stems: set[str] | None = None,
) -> Selection:
    if dinosaur_image_stems is None:
        dinosaur_image_stems = _dinosaur_image_stems(DINOSAUR_CARDS.source_dir())
    stmt = (
        select(Fossil, DinosaurType)
        .join(DinosaurType, Fossil.dinosaur_id == DinosaurType.id)
        .where(
            Fossil.llm_enriched.is_(True),  # type: ignore[attr-defined]
            col(Fossil.data_source) == DATA_SOURCE_ARCHIVE,
        )
    )
    if only:
        stmt = stmt.where(dino_name_match_clause(only))
    skipped = 0
    rows: list[tuple[bool, str, Fossil]] = []
    for fossil, dinosaur in session.exec(stmt).all():
        if FOSSIL.has_image(output_dir, str(fossil.id), existing_stems):
            skipped += 1
            continue
        rows.append((dinosaur.name.lower() in dinosaur_image_stems, dinosaur.name, fossil))
    rows.sort(key=lambda item: (0 if item[0] else 1, item[1].lower(), item[2].id))
    candidates = [
        ImageCandidate(
            row=fossil,
            stem=str(fossil.id),
            label=f'fossil {fossil.id} dino="{dinosaur_name}" dino_image={"yes" if has_card else "no"}',
            prompt=_fossil_prompt(fossil, dinosaur_name),
            rank=int(has_card),
        )
        for has_card, dinosaur_name, fossil in rows
    ]
    return candidates, skipped


def _dinosaur_image_stems(dinosaur_dir: Path) -> set[str]:
    """Lowercased stems across version folders (or flat fallback)."""
    versioned = scan_versioned_image_files(dinosaur_dir)
    if versioned:
        return {Path(item.filename).stem.lower() for item in versioned}
    return scan_existing_stems(dinosaur_dir, case_insensitive=True)


def _fossil_prompt(fossil: Fossil, dinosaur_name: str) -> Callable[[str], str]:
    return lambda template: build_fossil_image_prompt(
        fossil_to_image_prompt_dict(fossil), dinosaur_name=dinosaur_name, template=template
    )


# -- site types: every site type, most sites first ---------------------------------------------
def select_site_types(
    session: Session, *, output_dir: Path, existing_stems: set[str], only: list[int] | None = None
) -> Selection:
    stmt = (
        select(SiteType, func.count(Site.site_id).label("site_count"))
        .outerjoin(Site, col(Site.site_type_id) == col(SiteType.id))
        .group_by(SiteType.id)
        .order_by(func.count(Site.site_id).desc(), SiteType.id)
    )
    if only:
        stmt = stmt.where(col(SiteType.id).in_(only))
    skipped = 0
    candidates: list[ImageCandidate] = []
    for site_type, site_count in session.exec(stmt).all():
        if site_type.id is None:
            continue
        stem = site_type_image_key(period=site_type.period, rock_type=site_type.rock_type)
        legacy = str(site_type.id)
        if SITE_TYPE.has_image(output_dir, stem, existing_stems) or SITE_TYPE.has_image(
            output_dir, legacy, existing_stems
        ):
            skipped += 1
            continue
        candidates.append(
            ImageCandidate(
                row=site_type,
                stem=stem,
                label=(
                    f"site_type {site_type.id} sites={int(site_count or 0)} "
                    f'period="{site_type.period}" rock="{site_type.rock_type}"'
                ),
                prompt=_site_type_prompt(site_type.period, site_type.rock_type),
                rank=int(site_count or 0),
                legacy_stems=(legacy,),
            )
        )
    return candidates, skipped


def _site_type_prompt(period: str, rock_type: str) -> Callable[[str], str]:
    return lambda template: build_site_type_image_prompt(period=period, rock_type=rock_type, template=template)


# -- tools: every tool type, by name -----------------------------------------------------------
def select_tools(
    session: Session, *, output_dir: Path, existing_stems: set[str], only: list[str] | None = None
) -> Selection:
    stmt = select(ToolType).order_by(ToolType.name)
    names = {(name or "").strip() for name in only or []} - {""}
    if names:
        stmt = stmt.where(col(ToolType.name).in_(sorted(names)))
    skipped = 0
    candidates: list[ImageCandidate] = []
    for tool in session.exec(stmt).all():
        if TOOL.has_image(output_dir, tool.name, existing_stems):
            skipped += 1
            continue
        candidates.append(
            ImageCandidate(row=tool, stem=tool.name, label=f'"{tool.name}" (id={tool.id})', prompt=_tool_prompt(tool))
        )
    return candidates, skipped


def _tool_prompt(tool: ToolType) -> Callable[[str], str]:
    data = {
        "name": tool.name,
        "category": tool.category,
        "scientific_tool": tool.scientific_tool,
        "description": tool.description,
        "rarity": tool.rarity,
    }
    return lambda template: build_tool_image_prompt(data, template=template)


# -- the registry ------------------------------------------------------------------------------
def _by_name(rows: list[Any], name: str) -> Any:
    return next((row for row in rows if row.name == name), None)


DINOSAUR = ImageKind(
    name="dinosaur",
    noun="dinosaur",
    cards=DINOSAUR_CARDS,
    prompt_template=dinosaur_image_prompt_template,
    select=select_dinosaurs,
    case_insensitive=True,
    sync=CuratedImageKind(
        label="dinosaur",
        cards=DINOSAUR_CARDS,
        sync_secret=lambda: settings.dinosaur_image_sync_secret,
        load_rows=lambda session: list(session.exec(select(DinosaurType)).all()),
        match_files=lambda rows, root: DINOSAUR_CARDS.match_files(
            DINOSAUR_CARDS.scan(root), {row.name for row in rows}
        ),
        match_key=lambda match: match.name,
        row_key=lambda row: row.name,
        row_for_match=lambda session, rows, match: _by_name(rows, match.name),
        latest_for_match=lambda match, root: DINOSAUR_CARDS.latest(match.name, root),
        latest_for_row=lambda row, root: DINOSAUR_CARDS.catalog(row.name, root),
    ),
)

FOSSIL = ImageKind(
    name="fossil",
    noun="fossil",
    cards=FOSSIL_CARDS,
    prompt_template=fossil_image_prompt_template,
    select=select_fossils,
    flat_to_original=True,
    sync=CuratedImageKind(
        label="fossil",
        cards=FOSSIL_CARDS,
        sync_secret=lambda: settings.fossil_image_sync_secret,
        load_rows=lambda session: list(session.exec(select(Fossil)).all()),
        match_files=lambda rows, root: match_fossil_files(FOSSIL_CARDS.scan(root), {row.id for row in rows}),
        match_key=lambda match: match.fossil_id,
        row_key=lambda row: row.id,
        row_for_match=lambda session, rows, match: session.get(Fossil, match.fossil_id),
        latest_for_match=lambda match, root: latest_relative_path_for_fossil(root, match.fossil_id),
        latest_for_row=lambda row, root: latest_relative_path_for_fossil(root, int(row.id)),
    ),
)

SITE_TYPE = ImageKind(
    name="site_type",
    noun="site-type",
    cards=SITE_TYPE_CARDS,
    prompt_template=site_type_image_prompt_template,
    select=select_site_types,
    sync=CuratedImageKind(
        label="site-type",
        cards=SITE_TYPE_CARDS,
        sync_secret=lambda: settings.site_type_image_sync_secret,
        load_rows=lambda session: list(session.exec(select(SiteType)).all()),
        match_files=lambda rows, root: match_site_type_files(SITE_TYPE_CARDS.scan(root), rows),
        match_key=lambda match: site_type_image_key(period=match.period, rock_type=match.rock_type),
        row_key=lambda row: site_type_image_key(period=row.period, rock_type=row.rock_type),
        row_for_match=lambda session, rows, match: session.get(SiteType, match.site_type_id),
        latest_for_match=lambda match, root: latest_relative_path_for_site_type(
            period=match.period, rock_type=match.rock_type, root=root
        ),
        latest_for_row=lambda row, root: latest_relative_path_for_site_type(
            period=row.period, rock_type=row.rock_type, root=root
        ),
    ),
)

TOOL = ImageKind(
    name="tool",
    noun="tool",
    cards=TOOL_CARDS,
    prompt_template=tool_image_prompt_template,
    select=select_tools,
    case_insensitive=True,
    attempts=1,  # tools take one attempt and pause between images
    pause_after_image=INTER_GENERATION_DELAY_SECONDS,
    sync=CuratedImageKind(
        label="tool",
        cards=TOOL_CARDS,
        sync_secret=lambda: settings.tool_image_sync_secret,
        load_rows=lambda session: list(session.exec(select(ToolType)).all()),
        match_files=lambda rows, root: TOOL_CARDS.match_files(TOOL_CARDS.scan(root), {row.name for row in rows}),
        match_key=lambda match: match.name,
        row_key=lambda row: row.name,
        row_for_match=lambda session, rows, match: _by_name(rows, match.name),
        latest_for_match=lambda match, root: TOOL_CARDS.latest(match.name, root),
        latest_for_row=lambda row, root: TOOL_CARDS.catalog(row.name, root),
    ),
)

# Order is the admin routers' order in the API.
IMAGE_KINDS: dict[str, ImageKind] = {kind.name: kind for kind in (DINOSAUR, FOSSIL, SITE_TYPE, TOOL)}


# -- generating --------------------------------------------------------------------------------
def generate_images(
    kind: ImageKind,
    session: Session,
    *,
    dry_run: bool = False,
    max_items: int | None = None,
    only: list[Any] | None = None,
    version: str,
) -> GenerateSummary:
    """Generate the missing cards of ``kind`` into a named version folder.

    ``version`` is a required folder name (e.g. ``Original``, ``Summer 26``); ``only`` limits
    the rows (dinosaur names for dinosaurs and fossils, site-type ids, tool names).
    """
    logger = logging.getLogger(kind.job_id)
    if not settings.openai_api_key.strip():
        raise RuntimeError(f"OPENAI_API_KEY is required for {kind.noun} image generation")

    version_name = require_generation_version(version)
    output_dir = version_dir(kind.cards.source_dir(), version_name)
    meta = ensure_version_meta(output_dir, default_prompt=kind.prompt_template())
    prompt_template = str(meta.get("prompt") or kind.prompt_template())

    existing_stems = scan_existing_stems(output_dir, case_insensitive=kind.case_insensitive)
    start = time.monotonic()
    counters = GenerateCounters()
    cost_usd = 0.0

    candidates, skipped_existing = kind.select(
        session, output_dir=output_dir, existing_stems=existing_stems, only=only
    )
    logger.info("=== %s ===", kind.job_id)
    logger.info("version: %s", version_name)
    logger.info("output_dir: %s", output_dir)
    logger.info("model: %s", settings.openai_image_model)
    logger.info("candidates: %d (skipped_existing: %d)", len(candidates), skipped_existing)
    logger.info("max_items: %s  dry_run: %s", max_items if max_items is not None else "none", dry_run)

    for candidate in candidates:
        if max_items is not None and counters.generated >= max_items:
            break
        label = candidate.label
        if any(kind.has_image(output_dir, stem, existing_stems) for stem in (candidate.stem, *candidate.legacy_stems)):
            counters.skipped += 1
            logger.info("%s · SKIP · image exists", label)
            continue

        prompt = candidate.prompt(prompt_template)
        if prompt is None:
            counters.skipped += 1
            logger.info("%s · SKIP · no article text", label)
            continue
        output_path = output_png_path(output_dir, candidate.stem)

        if dry_run:
            counters.generated += 1
            logger.info("%s · DRY-RUN · would write %s (prompt_len=%d)", label, output_path.name, len(prompt))
            continue

        outcome = generate_with_retries(prompt, output_path, feature=f"{kind.name}_image", attempts=kind.attempts)
        if outcome.succeeded:
            existing_stems.add(kind._stem_key(candidate.stem))
            if outcome.existed:
                counters.skipped += 1
                logger.info("%s · SKIP · image exists", label)
            else:
                cost_usd += outcome.cost_usd
                counters.generated += 1
                logger.info("%s · OK -> %s/%s", label, version_name, output_path.name)
                if kind.pause_after_image:
                    time.sleep(kind.pause_after_image)
        else:
            counters.failed += 1
            logger.error("%s · FAIL · %s", label, short_error(outcome.error))
            if outcome.unavailable:
                logger.error("Stopping: image generation is unavailable (no key, no credit or over a limit)")
                break

    summary = GenerateSummary(
        total_candidates=len(candidates),
        skipped_existing=skipped_existing,
        counters=counters,
        dry_run=dry_run,
        elapsed_s=time.monotonic() - start,
        cost_usd=cost_usd,
        output_dir=str(output_dir),
        version=version_name,
    )
    logger.info("--- summary ---")
    logger.info(
        "version: %s  generated: %d  skipped: %d  failed: %d  elapsed: %.1fs  cost: $%.2f",
        summary.version,
        summary.counters.generated,
        summary.counters.skipped,
        summary.counters.failed,
        summary.elapsed_s,
        summary.cost_usd,
    )
    return summary
