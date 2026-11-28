"""Orchestrate OpenAI enrichment of dinosaur content on dinosaur_type."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy import and_, case, or_, update
from sqlmodel import Session, col, func, select

from app.core.config import settings
from app.models.dinosaur_type import DinosaurType
from app.features.ingestion.application.dinosaur_enrichment.prompt import build_enrichment_prompt
from app.features.ingestion.application.dinosaur_enrichment.validate import validate_llm_enrichment
from app.features.media.public import DINOSAUR_CURATED_MEDIA_PATH as CURATED_MEDIA_PATH
from app.features.ingestion.public import dino_name_match_clause
from app.features.ingestion.application.enrichment_common import (
    EnrichCounters,
    EnrichSummary,
    enrich_exit_code as shared_enrich_exit_code,
)
from app.features.ingestion.infrastructure.llm.client import call_openai_api

logger = logging.getLogger("dinosaur_enrich")

# Small JSON payload; thinking_budget kept for call-site compat (ignored by OpenAI)
# by internal reasoning (which caused truncated JSON at the old 2048 cap).
_DINOSAUR_ENRICH_MAX_OUTPUT_TOKENS = 4096

_LLM_FIELDS = (
    DinosaurType.length,
    DinosaurType.mass,
    DinosaurType.location,
    DinosaurType.short_description,
    DinosaurType.diet_type,
)

# Re-export for callers/tests that import from this module.
__all__ = [
    "EnrichCounters",
    "EnrichSummary",
    "enrich_dinosaurs",
    "enrich_exit_code",
    "reset_llm_enriched_flags",
]


def _llm_output_field_missing():
    parts = [or_(col(field).is_(None), col(field) == "") for field in _LLM_FIELDS]
    return or_(*parts)


def _has_curated_image():
    return and_(
        col(DinosaurType.main_image_url).is_not(None),
        col(DinosaurType.main_image_url).contains(CURATED_MEDIA_PATH),
    )


def reset_llm_enriched_flags(
    session: Session,
    *,
    dinos: list[str] | None = None,
    dry_run: bool = False,
) -> int:
    """Clear llm_enriched so an interrupted overwrite run can resume without --overwrite."""
    base_filter = and_(
        DinosaurType.llm_enriched.is_(True),  # type: ignore[attr-defined]
        DinosaurType.article.is_not(None),  # type: ignore[union-attr]
    )
    if dry_run:
        stmt = select(func.count()).select_from(DinosaurType).where(base_filter)
        if dinos:
            stmt = stmt.where(dino_name_match_clause(dinos))
        return int(session.exec(stmt).one())

    values = {"llm_enriched": False, "llm_enriched_at": None}
    if dinos:
        type_ids = select(DinosaurType.id).where(dino_name_match_clause(dinos))
        stmt = (
            update(DinosaurType)
            .values(**values)
            .where(base_filter, col(DinosaurType.id).in_(type_ids))
        )
    else:
        stmt = update(DinosaurType).values(**values).where(base_filter)
    result = session.exec(stmt)
    session.commit()
    return int(result.rowcount or 0)


def _eligible_when_not_include_enriched():
    reenrich = and_(
        DinosaurType.llm_enriched.is_(True),  # type: ignore[attr-defined]
        _llm_output_field_missing(),
        DinosaurType.article_date.is_not(None),  # type: ignore[union-attr]
        or_(
            DinosaurType.llm_enriched_at.is_(None),  # type: ignore[union-attr]
            col(DinosaurType.article_date) > col(DinosaurType.llm_enriched_at),
        ),
    )
    return or_(
        DinosaurType.llm_enriched.is_(False),  # type: ignore[attr-defined]
        reenrich,
    )


def _select_candidates(
    session: Session,
    *,
    include_enriched: bool,
    max_records: int | None,
    dinos: list[str] | None = None,
) -> list[DinosaurType]:
    """Types with article that still need enrichment."""
    stmt = select(DinosaurType).where(DinosaurType.article.is_not(None))  # type: ignore[union-attr]
    if not include_enriched:
        stmt = stmt.where(_eligible_when_not_include_enriched())
    if dinos:
        stmt = stmt.where(dino_name_match_clause(dinos))

    custom_image_priority = case(
        (_has_curated_image(), 0),
        else_=1,
    )
    if include_enriched:
        stmt = stmt.order_by(custom_image_priority, DinosaurType.id)  # type: ignore[arg-type]
    else:
        enrich_priority = case(
            (
                and_(
                    DinosaurType.llm_enriched.is_(False),  # type: ignore[attr-defined]
                    _has_curated_image(),
                ),
                0,
            ),
            (DinosaurType.llm_enriched.is_(False), 1),  # type: ignore[attr-defined]
            else_=2,
        )
        stmt = stmt.order_by(
            enrich_priority,
            custom_image_priority,
            DinosaurType.id,  # type: ignore[arg-type]
        )
    if max_records is not None:
        stmt = stmt.limit(max_records)
    return list(session.exec(stmt).all())


def _apply_enrichment(dino_type: DinosaurType, raw: dict) -> None:
    validated = validate_llm_enrichment(raw)
    dino_type.length = validated.length
    dino_type.mass = validated.mass
    dino_type.location = validated.location
    dino_type.diet_type = validated.diet_type
    dino_type.short_description = validated.short_description
    dino_type.llm_enriched = True
    dino_type.llm_enriched_at = datetime.now(timezone.utc)


def enrich_dinosaurs(
    session: Session,
    *,
    dry_run: bool = False,
    overwrite: bool = False,
    max_records: int | None = None,
    dinos: list[str] | None = None,
) -> EnrichSummary:
    """Enrich dinosaur types via OpenAI API."""
    if not settings.resolved_openai_api_key:
        raise RuntimeError("OPENAI_API_KEY (or AZURE_OPENAI_API_KEY) is required for dinosaur enrichment")

    cap = max_records if max_records is not None else settings.dinosaur_enrich_max_records
    delay_s = settings.dinosaur_enrich_request_delay_ms / 1000.0

    start = time.monotonic()
    counters = EnrichCounters()

    if overwrite and not dry_run:
        reset_count = reset_llm_enriched_flags(session, dinos=dinos)
        logger.info(
            "dinosaur_enrich: reset llm_enriched count=%d dinos=%s",
            reset_count,
            dinos,
        )

    candidates = _select_candidates(
        session,
        include_enriched=overwrite and dry_run,
        max_records=cap,
        dinos=dinos,
    )
    total = len(candidates)

    logger.info(
        "dinosaur_enrich: starting total_candidates=%d overwrite=%s dinos=%s",
        total,
        overwrite,
        dinos,
    )

    for index, dino_type in enumerate(candidates, start=1):
        prefix = f"dinosaur_enrich: [{index}/{total}] {dino_type.name} type={dino_type.id}"
        try:
            if not dino_type.article:
                counters.skipped += 1
                logger.info("%s action=skip reason=no_article", prefix)
                continue

            system_instruction, user_prompt = build_enrichment_prompt(
                name=dino_type.name,
                article=dino_type.article,
            )
            raw, _usage = call_openai_api(
                user_prompt,
                system_instruction=system_instruction,
                response_mime_type_json=True,
                max_output_tokens=_DINOSAUR_ENRICH_MAX_OUTPUT_TOKENS,
                thinking_budget=0,
                timeout_seconds=120,
                log_context=f"{dino_type.name}#{dino_type.id}",
            )

            if dry_run:
                validate_llm_enrichment(raw)
                counters.enriched += 1
                logger.info("%s action=enrich reason=dry_run", prefix)
            else:
                _apply_enrichment(dino_type, raw)
                session.add(dino_type)
                session.commit()
                counters.enriched += 1
                reason = "overwrite" if overwrite else "new"
                logger.info("%s action=enrich reason=%s", prefix, reason)

        except Exception as exc:
            counters.failed += 1
            logger.error("%s action=failed error=%s", prefix, exc)
            session.rollback()

        if index < total and delay_s > 0:
            time.sleep(delay_s)

    elapsed = time.monotonic() - start
    summary = EnrichSummary(
        total_candidates=total,
        counters=counters,
        dry_run=dry_run,
        overwrite=overwrite,
        elapsed_s=elapsed,
    )
    logger.info(
        "dinosaur_enrich: finished enriched=%d skipped=%d failed=%d "
        "overwrite=%s dry_run=%s elapsed_s=%.1f",
        counters.enriched,
        counters.skipped,
        counters.failed,
        overwrite,
        dry_run,
        elapsed,
    )
    return summary


def enrich_exit_code(summary: EnrichSummary) -> int:
    """Return non-zero if failure rate exceeds configured threshold."""
    return shared_enrich_exit_code(
        summary,
        failure_threshold=settings.dinosaur_enrich_failure_threshold,
    )