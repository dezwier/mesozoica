"""
Feature-owned entrypoint for all scheduled jobs, on the shared lfd-jobs scheduler
(learnfromdata shared/jobs/SPEC.md).

  python -m app.crons.runner
    Run every enabled job that is due (UTC): once per scheduled time, also when the
    container starts late or a tick was missed. Runs are recorded in lfd_job_runs.

  python -m app.crons.runner --job dinosaur_wiki_sync
    Run one job now (ignores schedule and enabled); useful for debugging.

  python -m app.crons.runner --list
    Show every job, its schedule and whether it is due.
"""

from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime, timezone
from typing import Any, Callable

from lfd_jobs import Scheduler, load_jobs
from lfd_jobs.runlog import SqlRunLog, advisory_lock

from app.crons.config import CRONS_YAML, cron_settings
from app.crons.jobs import (
    dinosaur_image_generate,
    dinosaur_knowledge,
    dinosaur_llm_enrich,
    dinosaur_wiki_sync,
    field_site_coordinate_prune,
    fossil_image_generate,
    fossil_llm_enrich,
    fossil_pbdb_sync,
    game_config_seed,
    site_sync,
    site_type_image_generate,
    site_type_sync,
    tool_image_generate,
    tool_sync,
    weather_sync,
)
from app.crons.logging_config import configure_cron_logging
from app.crons.railway_guard import require_railway_database
from app.features.ingestion.public import parse_dino_names

logger = logging.getLogger(__name__)




def _parse_catalog_groups(raw: Any) -> list[str] | None:
    if raw is None:
        return None
    values = raw if isinstance(raw, list) else str(raw).replace(",", " ").split()
    normalized = [str(value).strip().casefold() for value in values if str(value).strip()]
    return normalized or None


def _run_dinosaur_wiki_sync(params: dict[str, Any]) -> int:
    max_pages = params.get("max_pages")
    return dinosaur_wiki_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        overwrite=bool(params.get("overwrite", False)),
        max_pages=int(max_pages) if max_pages is not None else None,
        category=params.get("category"),
        dinos=params.get("dinos"),
        groups=_parse_catalog_groups(params.get("groups")),
    )


def _parse_knowledge_sources(raw: Any) -> list[str] | None:
    if raw is None:
        return None
    values = raw if isinstance(raw, list) else str(raw).replace(",", " ").split()
    normalized = [str(value).strip().casefold() for value in values if str(value).strip()]
    return normalized or None


def _run_dinosaur_knowledge(params: dict[str, Any]) -> int:
    return dinosaur_knowledge.run_knowledge_job(
        dry_run=bool(params.get("dry_run", False)),
        overwrite=bool(params.get("overwrite", False)),
        recreate_index=bool(params.get("recreate_index", False)),
        dinos=params.get("dinos"),
        sources=_parse_knowledge_sources(params.get("sources")),
        max_items=_parse_max_items(params.get("max_items")),
    )


def _run_dinosaur_llm_enrich(params: dict[str, Any]) -> int:
    max_records = params.get("max_records")
    return dinosaur_llm_enrich.run_enrich_job(
        dry_run=bool(params.get("dry_run", False)),
        overwrite=bool(params.get("overwrite", False)),
        max_records=int(max_records) if max_records is not None else None,
        dinos=params.get("dinos"),
    )


def _run_fossil_llm_enrich(params: dict[str, Any]) -> int:
    max_records = params.get("max_records")
    return fossil_llm_enrich.run_enrich_job(
        dry_run=bool(params.get("dry_run", False)),
        overwrite=bool(params.get("overwrite", False)),
        max_records=int(max_records) if max_records is not None else None,
        dinos=params.get("dinos"),
    )


def _parse_since(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    text = str(raw).strip()
    if not text:
        return None
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _run_fossil_pbdb_sync(params: dict[str, Any]) -> int:
    stale_days = params.get("stale_days")
    return fossil_pbdb_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        overwrite=bool(params.get("overwrite", False)),
        dinos=params.get("dinos"),
        since=_parse_since(params.get("since")),
        stale_days=int(stale_days) if stale_days is not None else None,
    )


def _parse_max_items(raw: Any) -> int | None:
    if raw is None:
        return None
    if raw in ("", "none", "null"):
        return None
    return int(raw)


def _run_dinosaur_image_generate(params: dict[str, Any]) -> int:
    return dinosaur_image_generate.run_generate_job(
        dry_run=bool(params.get("dry_run", False)),
        max_items=_parse_max_items(params.get("max_items")),
        dinos=params.get("dinos"),
        version=params.get("version"),
    )


def _run_fossil_image_generate(params: dict[str, Any]) -> int:
    return fossil_image_generate.run_generate_job(
        dry_run=bool(params.get("dry_run", False)),
        max_items=_parse_max_items(params.get("max_items")),
        dinos=params.get("dinos"),
        version=params.get("version"),
    )


def _parse_site_type_ids(raw: Any) -> list[int] | None:
    if raw is None:
        return None
    if isinstance(raw, int):
        return [raw]
    if isinstance(raw, list):
        return [int(value) for value in raw]
    text = str(raw).strip()
    if not text:
        return None
    return [int(part.strip()) for part in text.replace(",", " ").split() if part.strip()]


def _run_site_type_image_generate(params: dict[str, Any]) -> int:
    return site_type_image_generate.run_generate_job(
        dry_run=bool(params.get("dry_run", False)),
        max_items=_parse_max_items(params.get("max_items")),
        site_type_ids=_parse_site_type_ids(params.get("site_types")),
        version=params.get("version"),
    )


def _run_site_sync(params: dict[str, Any]) -> int:
    return site_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        dinos=params.get("dinos"),
    )


def _run_site_type_sync(params: dict[str, Any]) -> int:
    return site_type_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        dinos=params.get("dinos"),
    )


def _parse_tool_names(raw: Any) -> list[str] | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        return [part.strip() for part in text.replace(",", " ").split() if part.strip()]
    if isinstance(raw, list):
        return [str(value).strip() for value in raw if str(value).strip()]
    return None


def _run_tool_sync(params: dict[str, Any]) -> int:
    return tool_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        prune=bool(params.get("prune", False)),
        tools=_parse_tool_names(params.get("tools")),
    )


def _run_game_config_seed(params: dict[str, Any]) -> int:
    return game_config_seed.run_seed_job(
        dry_run=bool(params.get("dry_run", False)),
        force=bool(params.get("force", False)),
        prune=bool(params.get("prune", False)),
        note=str(params.get("note", "") or ""),
    )


def _run_field_site_coordinate_prune(params: dict[str, Any]) -> int:
    return field_site_coordinate_prune.run_prune_job(
        dry_run=bool(params.get("dry_run", False)),
    )


def _run_weather_sync(params: dict[str, Any]) -> int:
    return weather_sync.run_sync_job(
        dry_run=bool(params.get("dry_run", False)),
        past_days=int(params.get("past_days", 2)),
        forecast_days=int(params.get("forecast_days", 3)),
        batch_size=int(params.get("batch_size", 50)),
        prune_days=int(params.get("prune_days", 7)),
    )


def _run_tool_image_generate(params: dict[str, Any]) -> int:
    return tool_image_generate.run_generate_job(
        dry_run=bool(params.get("dry_run", False)),
        max_items=_parse_max_items(params.get("max_items")),
        tools=_parse_tool_names(params.get("tools")),
        version=params.get("version"),
    )


def _run_analytics_prune(params: dict[str, Any]) -> int:
    from app.core.analytics import analytics

    removed = analytics.prune(keep_days=int(params.get("keep_days", 400)))
    logger.info("analytics_prune: %s events removed", removed)
    return 0


_JOB_HANDLERS: dict[str, Callable[[dict[str, Any]], int]] = {
    "dinosaur_knowledge": _run_dinosaur_knowledge,
    "dinosaur_wiki_sync": _run_dinosaur_wiki_sync,
    "dinosaur_llm_enrich": _run_dinosaur_llm_enrich,
    "fossil_llm_enrich": _run_fossil_llm_enrich,
    "fossil_pbdb_sync": _run_fossil_pbdb_sync,
    "dinosaur_image_generate": _run_dinosaur_image_generate,
    "fossil_image_generate": _run_fossil_image_generate,
    "site_type_image_generate": _run_site_type_image_generate,
    "site_sync": _run_site_sync,
    "site_type_sync": _run_site_type_sync,
    "tool_sync": _run_tool_sync,
    "tool_image_generate": _run_tool_image_generate,
    "field_site_coordinate_prune": _run_field_site_coordinate_prune,
    "game_config_seed": _run_game_config_seed,
    "weather_sync": _run_weather_sync,
    "analytics_prune": _run_analytics_prune,
}

_IMAGE_GENERATE_JOBS = frozenset(
    {
        "dinosaur_image_generate",
        "fossil_image_generate",
        "site_type_image_generate",
        "tool_image_generate",
    }
)


def _require_image_generate_version(params: dict[str, Any]) -> str | None:
    """Return a non-empty version name, or None when missing/blank."""
    raw = params.get("version")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _with_version_check(job_id: str, handler: Callable[[dict[str, Any]], int]) -> Callable[[dict[str, Any]], int]:
    """Image generation writes to a named version folder: refuse to run without one."""

    def run(params: dict[str, Any]) -> int:
        version = _require_image_generate_version(params)
        if version is None:
            logger.error("Job %s requires --version (named folder, e.g. 'Original' or 'Summer 26')", job_id)
            return 1
        return handler({**params, "version": version})

    return run


def build_scheduler() -> Scheduler:
    from app.core.database import engine

    handlers = {
        job_id: _with_version_check(job_id, handler) if job_id in _IMAGE_GENERATE_JOBS else handler
        for job_id, handler in _JOB_HANDLERS.items()
    }
    # crons.yaml, then CRON_CONFIG_PATH, the admin's settings (lfd_cron_settings) and
    # CRON_<JOB_ID>_ENABLED=1|0.
    settings_overlay = cron_settings().overlay
    return Scheduler(
        lambda: load_jobs(CRONS_YAML, overlay=settings_overlay, env=dict(os.environ)),
        handlers,
        SqlRunLog(engine),
        lock=lambda: advisory_lock(engine, "mesozoica-cron"),
    )


def main(argv: list[str] | None = None) -> int:
    configure_cron_logging()
    require_railway_database()
    parser = argparse.ArgumentParser(description="Run scheduled jobs from app/crons/crons.yaml")
    parser.add_argument(
        "--job",
        metavar="ID",
        help="Run a single job by id now (ignores schedule). E.g. dinosaur_wiki_sync.",
    )
    parser.add_argument("--list", action="store_true", help="Show every job, its schedule and whether it is due.")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-fetch Wikipedia records even when already up to date (dinosaur_wiki_sync); "
        "updates dinosaur_type in place when content hash differs significantly. "
        "Re-run LLM enrichment (dinosaur_llm_enrich, fossil_llm_enrich); clears llm_enriched "
        "first so an interrupted overwrite can resume without --overwrite. "
        "Re-fetch PBDB fossil occurrences even when already synced (fossil_pbdb_sync); "
        "also clears fossils_insert_time first so an interrupted run can resume without --overwrite.",
    )
    parser.add_argument(
        "--category",
        metavar="NAME",
        help="Limit Wikipedia catalog sync to one category. Requires exactly one --group "
        '(e.g. --group dinosaur --category "Category:Feathered dinosaurs").',
    )
    parser.add_argument(
        "--group",
        metavar="ID",
        action="append",
        dest="groups",
        help="Limit dinosaur_wiki_sync to a catalog group (repeatable). "
        "Omitted syncs every enabled group in catalog_sources.yaml. "
        "With --dinos, pass at most one group (default dinosaur).",
    )
    parser.add_argument(
        "--dinos",
        metavar="NAME",
        nargs="+",
        help="Limit to specific dinosaurs by Wikipedia title (e.g. Tyrannosaurus). "
        "Pass multiple names or comma-separated names in one argument.",
    )
    parser.add_argument(
        "--sources",
        metavar="SOURCE",
        nargs="+",
        help="Limit dinosaur_knowledge to wikipedia and/or openalex.",
    )
    parser.add_argument(
        "--recreate-index",
        action="store_true",
        help="Explicitly delete and recreate the configured Azure knowledge index, then reindex.",
    )
    parser.add_argument(
        "--stale-days",
        metavar="N",
        type=int,
        help="Only sync dinosaurs whose fossils_insert_time is null or older than N days "
        "(fossil_pbdb_sync; ignored with --overwrite).",
    )
    parser.add_argument(
        "--since",
        metavar="ISO8601",
        help="Only sync dinosaurs whose fossils_insert_time is null or before this UTC "
        "timestamp (fossil_pbdb_sync; ignored with --overwrite).",
    )
    parser.add_argument(
        "--max-items",
        metavar="N",
        type=int,
        help="Maximum selected knowledge snapshots/items or successful image generations "
        "for jobs that support bounded runs.",
    )
    parser.add_argument(
        "--site-types",
        metavar="ID",
        nargs="+",
        type=int,
        help="Limit site-type image generation to specific site_type.id values "
        "(site_type_image_generate).",
    )
    parser.add_argument(
        "--tools",
        metavar="NAME",
        nargs="+",
        help="Limit to specific tools by branded name (e.g. \"Orbit Survey\"). "
        "Pass multiple names or comma-separated names in one argument.",
    )
    parser.add_argument(
        "--version",
        metavar="NAME",
        help="Mandatory named image version folder for all four image generate jobs "
        "(e.g. 'Original' or 'Summer 26'). Required for dinosaur_image_generate, "
        "fossil_image_generate, site_type_image_generate, and tool_image_generate.",
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Remove DB tool rows whose name is no longer in tools.json (tool_sync); "
        "trim old revisions (game_config_seed).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Publish the repo YAML as a new revision even when one already "
        "exists, overwriting admin edits (game_config_seed).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview work without writing (dinosaur_knowledge, image generation jobs, "
        "site_sync, site_type_sync, field_site_coordinate_prune, weather_sync).",
    )
    args = parser.parse_args(argv)

    overrides: dict[str, Any] = {}
    if args.overwrite:
        overrides["overwrite"] = True
    if args.category:
        overrides["category"] = args.category.strip()
    if args.groups:
        overrides["groups"] = args.groups
    dinos = parse_dino_names(args.dinos)
    if dinos:
        overrides["dinos"] = dinos
    sources = _parse_knowledge_sources(args.sources)
    if sources:
        overrides["sources"] = sources
    if args.recreate_index:
        overrides["recreate_index"] = True
    if args.stale_days is not None:
        overrides["stale_days"] = args.stale_days
    if args.since is not None:
        overrides["since"] = args.since
    if args.max_items is not None:
        overrides["max_items"] = args.max_items
    if args.site_types is not None:
        overrides["site_types"] = args.site_types
    tool_names = _parse_tool_names(args.tools)
    if tool_names:
        overrides["tools"] = tool_names
    if args.version is not None:
        overrides["version"] = args.version
    if args.prune:
        overrides["prune"] = True
    if args.force:
        overrides["force"] = True
    if args.dry_run:
        overrides["dry_run"] = True

    scheduler = build_scheduler()
    if args.list:
        due = {job.id for job in scheduler.due()}
        for job in scheduler.jobs():
            state = "due" if job.id in due else ("on" if job.enabled else "off")
            print(f"{job.id:32} {job.schedule:16} {state}")
        return 0
    if args.job:
        return scheduler.run(args.job, overrides or None)
    return scheduler.run_due()


if __name__ == "__main__":
    raise SystemExit(main())
