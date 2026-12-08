"""What the catalog lists (dinosaurs, fossils, sites, tools) share: filter normalisation and
seeded random paging.

A random page is a stable shuffle: rows are ordered by md5(id + seed), in SQL on Postgres and
in Python elsewhere (both give the same order), so a client paging with one seed sees every
row once.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from sqlalchemy import func
from sqlmodel import Session

from app.core.exceptions import ValidationError

MAX_SEED_LEN = 64
MESOZOIC_YOUNGER_MA = 66.0
MESOZOIC_OLDER_MA = 252.0


def normalize_text(value: str | None) -> str | None:
    """A search term without surrounding blanks, or None when there is none."""
    return (value or "").strip() or None


def normalize_ma_range(
    ma_younger: float | None, ma_older: float | None
) -> tuple[float | None, float | None, bool]:
    """(younger, older, time_filter_active): both bounds or neither, clamped to the Mesozoic.

    The filter is inactive when absent or when it spans the whole Mesozoic.
    """
    if ma_younger is None and ma_older is None:
        return None, None, False
    if ma_younger is None or ma_older is None:
        raise ValidationError("ma_younger and ma_older must both be provided")
    younger = max(MESOZOIC_YOUNGER_MA, min(float(ma_younger), MESOZOIC_OLDER_MA))
    older = max(MESOZOIC_YOUNGER_MA, min(float(ma_older), MESOZOIC_OLDER_MA))
    if younger > older:
        raise ValidationError("ma_younger must be less than or equal to ma_older")
    return younger, older, not (younger <= MESOZOIC_YOUNGER_MA and older >= MESOZOIC_OLDER_MA)


def require_seed(seed: str | None) -> str:
    normalized_seed = (seed or "").strip()
    if not normalized_seed:
        raise ValidationError("seed is required when sort=random")
    return normalized_seed[:MAX_SEED_LEN]


def seeded_key(row_id: Any, seed: str) -> str:
    """The shuffle key of one row: md5 of its id (or ids, concatenated) and the seed."""
    return hashlib.md5(f"{row_id}{seed}".encode()).hexdigest()


def seeded_random_page(
    session: Session,
    filtered: Any,
    *,
    id_column: Any,
    row_id: Callable[[Any], Any],
    seed: str,
    offset: int,
    limit: int,
) -> list[Any]:
    """One page of ``filtered`` in seeded random order (``seed`` from `require_seed`).

    ``id_column`` orders in SQL on Postgres; ``row_id`` reads the same id from a result row.
    """
    if session.get_bind().dialect.name == "postgresql":
        order = func.md5(func.concat(id_column, seed))
        return list(session.exec(filtered.order_by(order).offset(offset).limit(limit)).all())
    rows = list(session.exec(filtered).all())
    rows.sort(key=lambda row: seeded_key(row_id(row), seed))
    return rows[offset : offset + limit]
