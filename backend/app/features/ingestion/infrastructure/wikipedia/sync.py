"""Orchestrate Wikipedia dinosaur sync into the database."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.core.config import settings
from app.features.ingestion.catalog_sources import group_rank, select_catalog_groups
from app.features.ingestion.infrastructure.wikipedia.category import (
    CategoryMember,
    list_dinosaur_sync_batches,
)
from app.features.ingestion.infrastructure.wikipedia.client import WikipediaClient
from app.features.ingestion.infrastructure.wikipedia.content_hash import (
    article_change_metrics,
    revision_content_hash,
)
from app.features.ingestion.infrastructure.wikipedia.metadata import fetch_page_metadata
from app.features.ingestion.infrastructure.wikipedia.parser import parse_article_html
from app.features.specimens.public import DinosaurType

logger = logging.getLogger("wikipedia_sync")


@dataclass
class SyncCounters:
    types_added: int = 0
    types_updated: int = 0
    skipped: int = 0
    failed: int = 0
    disambiguation: int = 0


@dataclass
class SyncSummary:
    category: str
    total_candidates: int
    counters: SyncCounters = field(default_factory=SyncCounters)
    dry_run: bool = False
    elapsed_s: float = 0.0

    @property
    def failure_rate(self) -> float:
        attempted = (
            self.counters.types_added
            + self.counters.types_updated
            + self.counters.failed
        )
        if attempted == 0:
            return 0.0
        return self.counters.failed / attempted


def _is_stale(db_date: datetime | None, wiki_date: datetime) -> bool:
    if db_date is None:
        return True
    db_aware = db_date if db_date.tzinfo else db_date.replace(tzinfo=timezone.utc)
    wiki_aware = wiki_date if wiki_date.tzinfo else wiki_date.replace(tzinfo=timezone.utc)
    return wiki_aware > db_aware


def _is_incomplete(dino_type: DinosaurType | None) -> bool:
    """True when a type has no usable Wikipedia payload."""
    if dino_type is None:
        return True
    if not (dino_type.article or "").strip():
        return True
    if not dino_type.cladogram:
        return True
    return False


def _get_by_page_id(session: Session, page_id: int) -> DinosaurType | None:
    return session.exec(
        select(DinosaurType).where(DinosaurType.wikipedia_page_id == page_id)
    ).first()


def _find_existing(session: Session, *, page_id: int, title: str) -> DinosaurType | None:
    """Match by Wikipedia page id, then fall back to title for legacy stub rows."""
    by_page_id = _get_by_page_id(session, page_id)
    if by_page_id is not None:
        return by_page_id
    return session.exec(
        select(DinosaurType).where(DinosaurType.wikipedia_title == title)
    ).first()


def _apply_wiki_fields(
    row: DinosaurType,
    *,
    metadata,
    parsed,
    content_hash: str,
) -> None:
    """Overwrite Wikipedia/parsed fields; leave LLM enrichment fields untouched."""
    row.article_date = metadata.article_date
    row.content_hash = content_hash
    row.birth = parsed.birth
    row.death = parsed.death
    row.period = parsed.period
    row.cladogram = parsed.cladogram or {}
    row.diet_type = parsed.diet_type
    row.long_description = parsed.long_description
    row.article = parsed.article_html


def sync_dinosaurs(
    session: Session,
    *,
    category: str | None = None,
    max_pages: int | None = None,
    dry_run: bool = False,
    overwrite: bool = False,
    dinos: list[str] | None = None,
    groups: list[str] | None = None,
    client: WikipediaClient | None = None,
) -> SyncSummary:
    """Sync catalog genera from Wikipedia categories into the database.

    ``groups`` limits the registry selection. Omitted means every enabled
    group. ``--category`` requires exactly one group so new rows are tagged.
    """
    if category and (not groups or len(groups) != 1):
        raise ValueError("dinosaur_wiki_sync --category requires exactly one --group")
    if dinos and groups and len(groups) > 1:
        raise ValueError("dinosaur_wiki_sync --dinos accepts at most one --group")
    selected = select_catalog_groups(groups)
    if category:
        cat = category
    elif dinos:
        cat = "manual"
    else:
        cat = " + ".join(
            source.title for group in selected for source in group.categories
        )
    cap = max_pages if max_pages is not None else settings.wikipedia_sync_max_pages
    start = time.monotonic()
    counters = SyncCounters()
    interrupted = False
    processed = 0

    own_client = client is None
    wiki = client or WikipediaClient()
    batches: list[tuple[str, list[CategoryMember]]] = []
    total = 0
    try:
        if dinos:
            manual_group = selected[0].id if groups else "dinosaur"
            batches = [
                (
                    "manual",
                    [
                        CategoryMember(page_id=0, title=title, taxon_group=manual_group)
                        for title in dinos
                    ],
                )
            ]
        else:
            batches = list_dinosaur_sync_batches(
                wiki,
                category=category,
                max_pages=cap,
                groups=None if category else selected,
                group_id=selected[0].id if category else None,
            )

        total = sum(len(members) for _, members in batches)
        logger.info(
            "wikipedia_sync: starting categories=%s total_candidates=%d overwrite=%s dinos=%s",
            cat,
            total,
            overwrite,
            dinos,
        )

        try:
            processed = 0
            for batch_category, members in batches:
                batch_total = len(members)
                logger.info(
                    "wikipedia_sync: [%s] starting candidates=%d",
                    batch_category,
                    batch_total,
                )
                for index, member in enumerate(members, start=1):
                    processed += 1
                    prefix = (
                        f"wikipedia_sync: [{batch_category}] "
                        f"[{index}/{batch_total}] {member.title}"
                    )
                    try:
                        source_category = member.source_category
                        if not source_category and batch_category != "manual":
                            source_category = batch_category
                        outcome = _process_member(
                            session,
                            wiki,
                            member,
                            dry_run=dry_run,
                            overwrite=overwrite,
                            taxon_group=member.taxon_group,
                            source_category=source_category,
                        )
                        if outcome == "types_added":
                            counters.types_added += 1
                            logger.info("%s action=types_added", prefix)
                        elif outcome == "types_updated":
                            counters.types_updated += 1
                            logger.info("%s action=types_updated", prefix)
                        elif outcome == "skip_same_hash":
                            counters.skipped += 1
                            logger.info("%s action=skip reason=same_hash", prefix)
                        elif outcome == "skip_minor_change":
                            counters.skipped += 1
                            logger.info("%s action=skip reason=minor_change", prefix)
                        elif outcome == "skip_current":
                            counters.skipped += 1
                            logger.info("%s action=skip reason=up_to_date", prefix)
                        elif outcome == "skip_disambiguation":
                            counters.disambiguation += 1
                            counters.skipped += 1
                            logger.warning(
                                "%s action=skip reason=disambiguation", prefix
                            )

                        if not dry_run and outcome in (
                            "types_added",
                            "types_updated",
                            "skip_same_hash",
                            "skip_minor_change",
                        ):
                            session.commit()
                    except Exception as exc:
                        counters.failed += 1
                        logger.error("%s action=failed error=%s", prefix, exc)
                        session.rollback()
                logger.info(
                    "wikipedia_sync: [%s] finished processed=%d",
                    batch_category,
                    batch_total,
                )
        except KeyboardInterrupt:
            interrupted = True
            logger.warning(
                "wikipedia_sync: interrupted after %d/%d records; progress committed through last successful record",
                processed,
                total,
            )
    finally:
        if own_client:
            wiki.close()

    elapsed = time.monotonic() - start
    summary = SyncSummary(
        category=cat,
        total_candidates=total,
        counters=counters,
        dry_run=dry_run,
        elapsed_s=elapsed,
    )
    logger.info(
        "wikipedia_sync: finished types_added=%d types_updated=%d skipped=%d "
        "failed=%d disambiguation=%d overwrite=%s dry_run=%s interrupted=%s elapsed_s=%.1f",
        counters.types_added,
        counters.types_updated,
        counters.skipped,
        counters.failed,
        counters.disambiguation,
        overwrite,
        dry_run,
        interrupted,
        elapsed,
    )
    if interrupted:
        raise KeyboardInterrupt
    return summary


def _change_metrics(current: DinosaurType | None, parsed):
    if current is None:
        return None
    return article_change_metrics(
        old_article=current.article,
        new_article=parsed.article_html,
        old_birth=current.birth,
        new_birth=parsed.birth,
        old_death=current.death,
        new_death=parsed.death,
        old_period=current.period,
        new_period=parsed.period,
        old_diet_type=current.diet_type,
        new_diet_type=parsed.diet_type,
        old_cladogram=current.cladogram,
        new_cladogram=parsed.cladogram,
        old_long_description=current.long_description,
        new_long_description=parsed.long_description,
    )


def _bump_article_date(
    row: DinosaurType,
    *,
    article_date: datetime | None,
) -> None:
    if article_date is not None and row.article_date != article_date:
        row.article_date = article_date


def _log_wiki_decision(
    *,
    title: str,
    action: str,
    current: DinosaurType | None,
    parsed,
) -> None:
    """Log change metrics for update / minor-skip decisions."""
    if current is None:
        logger.info(
            "wikipedia_sync: %s %s detail=no_prior_content",
            title,
            action,
        )
        return
    metrics = _change_metrics(current, parsed)
    assert metrics is not None
    logger.info(
        "wikipedia_sync: %s %s %s",
        title,
        action,
        metrics.summary(),
    )


def _claim_catalog_identity(
    row: DinosaurType,
    *,
    taxon_group: str,
    source_category: str | None,
) -> None:
    """Keep an earlier catalog group. Refresh the admitting category when seen."""
    incoming = (taxon_group or "dinosaur").strip().casefold()
    current = (row.taxon_group or "dinosaur").strip().casefold()
    if group_rank(incoming) <= group_rank(current):
        row.taxon_group = incoming
    if source_category:
        row.source_category = source_category


def _process_member(
    session: Session,
    wiki: WikipediaClient,
    member: CategoryMember,
    *,
    dry_run: bool,
    overwrite: bool,
    taxon_group: str = "dinosaur",
    source_category: str | None = None,
) -> str:
    metadata = fetch_page_metadata(wiki, member.title)
    if metadata.is_disambiguation:
        return "skip_disambiguation"

    existing = _find_existing(session, page_id=metadata.page_id, title=metadata.title)
    is_stale = _is_stale(
        existing.article_date if existing else None, metadata.article_date
    )
    incomplete = _is_incomplete(existing)
    if existing and not overwrite and not is_stale and not incomplete:
        return "skip_current"

    payload = wiki.page_with_html(member.title)
    parsed = parse_article_html(str(payload.get("html", "")))
    new_hash = revision_content_hash(
        article=parsed.article_html,
        long_description=parsed.long_description,
        birth=parsed.birth,
        death=parsed.death,
        period=parsed.period,
        diet_type=parsed.diet_type,
        cladogram=parsed.cladogram,
    )

    def _significant_vs_current() -> bool:
        if existing is None or incomplete:
            return True
        metrics = _change_metrics(existing, parsed)
        assert metrics is not None
        return metrics.is_significant

    if dry_run:
        if existing is None:
            return "types_added"
        if existing.content_hash == new_hash:
            return "skip_same_hash"
        if not _significant_vs_current():
            _log_wiki_decision(
                title=metadata.title,
                action="skip_minor_change",
                current=existing,
                parsed=parsed,
            )
            return "skip_minor_change"
        _log_wiki_decision(
            title=metadata.title,
            action="types_updated",
            current=existing,
            parsed=parsed,
        )
        return "types_updated"

    now = datetime.now(timezone.utc)
    if existing is None:
        row = DinosaurType(
            name=metadata.title,
            wikipedia_page_id=metadata.page_id,
            wikipedia_title=metadata.title,
            insert_date=now,
            main_image_url=metadata.image_url,
            llm_enriched=False,
            llm_enriched_at=None,
            cladogram={},
            taxon_group=(taxon_group or "dinosaur").strip().casefold(),
            source_category=source_category,
        )
        _apply_wiki_fields(
            row, metadata=metadata, parsed=parsed, content_hash=new_hash
        )
        session.add(row)
        return "types_added"

    # Identity / catalog image updates.
    existing.name = metadata.title
    existing.wikipedia_page_id = metadata.page_id
    existing.wikipedia_title = metadata.title
    if existing.main_image_url is None and metadata.image_url:
        existing.main_image_url = metadata.image_url

    if existing.content_hash == new_hash:
        _bump_article_date(existing, article_date=metadata.article_date)
        _claim_catalog_identity(
            existing, taxon_group=taxon_group, source_category=source_category
        )
        session.add(existing)
        return "skip_same_hash"

    if not _significant_vs_current():
        _bump_article_date(existing, article_date=metadata.article_date)
        _claim_catalog_identity(
            existing, taxon_group=taxon_group, source_category=source_category
        )
        session.add(existing)
        _log_wiki_decision(
            title=metadata.title,
            action="skip_minor_change",
            current=existing,
            parsed=parsed,
        )
        return "skip_minor_change"

    _log_wiki_decision(
        title=metadata.title,
        action="types_updated",
        current=existing,
        parsed=parsed,
    )
    _apply_wiki_fields(
        existing, metadata=metadata, parsed=parsed, content_hash=new_hash
    )
    _claim_catalog_identity(
        existing, taxon_group=taxon_group, source_category=source_category
    )
    session.add(existing)
    return "types_updated"


def sync_exit_code(summary: SyncSummary) -> int:
    """Return non-zero if failure rate exceeds configured threshold."""
    threshold = settings.wikipedia_sync_failure_threshold
    if summary.counters.failed == 0:
        return 0
    if summary.failure_rate > threshold:
        return 1
    return 0
