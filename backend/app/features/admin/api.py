"""The shared admin pages, Users, Ops, Config and Analytics (learnfromdata shared/admin/SPEC.md), for Mesozoica.

Mounted at /api/v1/admin/lfd. Only the admin gateway (private.learnfromdata.ai) gets in, with
ADMIN_GATEWAY_KEY. Ops shows the field job queue and the scheduled jobs (crons.yaml), whose
settings the admin edits in lfd_cron_settings; the cron runner reads them the same way.
"""

from lfd_admin import AdminApp, admin_router
from lfd_jobs import load_jobs
from lfd_jobs.runlog import SqlRunLog
from sqlmodel import Session

from app.core.admin_config import config
from app.core.analytics import analytics
from app.core.config import settings
from app.core.database import engine, get_session
from app.crons.config import CRONS_YAML, cron_settings
from app.features.accounts.public import User, delete_user_account
from app.features.field.public import field_job_queue


def _delete_user(session: Session, user_id: int) -> None:
    user = session.get(User, user_id)
    if user is not None:
        delete_user_account(session, user)


router = admin_router(
    AdminApp(
        session=get_session,
        user_model=User,
        name_fields=("full_name", "display_name", "username"),
        delete_user=_delete_user,
        gateway_key=lambda: settings.admin_gateway_key,
        gateway_user_email=lambda: settings.admin_gateway_user_email,
        user_columns=lambda _s, users: {u.id: {"Username": u.username, "Level": u.level} for u in users},
        jobs=field_job_queue,
        scheduled=lambda: load_jobs(CRONS_YAML, overlay=cron_settings().overlay),
        runs=SqlRunLog(engine),
        cron_defaults=lambda: load_jobs(CRONS_YAML, env={}),
        cron_settings=cron_settings(),
        config=config,
        analytics=analytics,
    )
)

routers = (router,)
