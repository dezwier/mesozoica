"""Recompute user skill XP from discoveries + distance using current leveling.yaml."""

from __future__ import annotations

import argparse
import logging
import sys

from sqlmodel import Session, select

from app.core.database import engine
from app.crons.railway_guard import require_railway_database
from app.features.accounts.models.user import User
from app.features.game_config.domain import get_game_config
from app.features.progression.application.backfill import backfill_user_levels

logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill skill / career XP for all users from site & fossil "
            "discoveries plus walked distance, using skill main_params XP."
        )
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would change without writing to the database.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if not args.dry_run:
        require_railway_database()

    get_game_config.cache_clear()
    site_cfg = get_game_config().site_discovery
    fossil_cfg = get_game_config().fossil_detection
    logger.info(
        "xp site_discovery=%s fossil_discovery=%s active_100m=%s passive_km=%s",
        site_cfg.discover_site_xp,
        fossil_cfg.main_params.get("locate_fossil_in_situ_xp"),
        site_cfg.explore_100m_actively_xp,
        site_cfg.explore_100m_passively_xp,
    )

    with Session(engine) as session:
        users = list(session.exec(select(User)).all())
        logger.info("users=%s dry_run=%s", len(users), args.dry_run)
        for user in users:
            before = int((user.skill_xp or {}).get("field_survey", 0))
            backfill_user_levels(session, user)
            after = int((user.skill_xp or {}).get("field_survey", 0))
            logger.info(
                "user id=%s username=%s discover_site_xp %s -> %s (level %s)",
                user.id,
                user.username,
                before,
                after,
                user.level,
            )
        if args.dry_run:
            session.rollback()
            logger.info("dry-run complete (no writes)")
        else:
            session.commit()
            logger.info("committed %s users", len(users))

    return 0


if __name__ == "__main__":
    sys.exit(main())
