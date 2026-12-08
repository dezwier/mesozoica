"""Analytics on the shared lfd-analytics: events in `lfd_events`, in Mesozoica's Postgres.

The phone sends its events to POST /api/v1/analytics/events; the API records the game's steps
with `analytics.track`; the shared admin's Analytics page reads the figures. See learnfromdata
shared/analytics/SPEC.md.
"""

from __future__ import annotations

from lfd_analytics import Analytics, analytics_tables
from sqlmodel import SQLModel

from app.core.database import engine

# On SQLModel's metadata too, so create_all (tests) and Alembic know the table.
analytics_tables(SQLModel.metadata)

analytics = Analytics(engine)
