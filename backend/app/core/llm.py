"""OpenAI for Mesozoica, through the shared lfd-llm (learnfromdata shared/llm/SPEC.md).

One `LLM` per process; every call lands in `lfd_llm_usage` with the feature that made it.
"""

from __future__ import annotations

from functools import lru_cache

from lfd_llm import LLM, UsageStore, usage_table
from sqlmodel import SQLModel

from app.core.config import settings
from app.core.database import engine

# On SQLModel's metadata too, so create_all (tests) and Alembic know the table.
usage_table(SQLModel.metadata)


@lru_cache
def get_llm() -> LLM:
    from app.core.admin_config import config

    limit = settings.llm_daily_limit_usd
    return LLM(
        app="mesozoica",
        api_key=settings.openai_api_key.strip() or None,
        store=UsageStore(engine),
        model=settings.openai_model.strip() or "gpt-5-mini",
        image_model=settings.openai_image_model.strip() or "gpt-image-2.5-flare",
        image_size=settings.openai_image_size.strip() or "1024x1536",
        image_quality=settings.openai_image_quality.strip() or "low",
        daily_limit_usd=limit if limit > 0 else None,
        # Each user's daily allowance, from the admin's Config page (default: the env).
        user_limit=lambda _user_id: config.get("llm_user_daily_limit_usd") or None,
    )
