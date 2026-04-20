"""
scheduler.py — Jobs agendados:
  - check_followups : a cada minuto, envia follow-up para usuários que viram catálogo há 5+ min
  - send_daily_report: todo dia às 20h, envia relatório de leads ao admin
"""

from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot import send_followup
from db import SessionLocal, get_users_pending_followup
from report import send_daily_report  # noqa: F401 — reexportado para o scheduler

FOLLOWUP_DELAY_MINUTES = 5

scheduler = AsyncIOScheduler(timezone="America/Sao_Paulo")


async def check_followups() -> None:
    """Envia follow-up para quem recebeu catálogo há FOLLOWUP_DELAY_MINUTES minutos e ainda não respondeu."""
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(minutes=FOLLOWUP_DELAY_MINUTES)
        users = get_users_pending_followup(db, cutoff)
        for user in users:
            await send_followup(db, user)
    finally:
        db.close()


def start_scheduler() -> None:
    scheduler.add_job(check_followups, "interval", minutes=1, id="followups", replace_existing=True)
    scheduler.add_job(
        send_daily_report,
        CronTrigger(hour=20, minute=0),
        id="daily_report",
        replace_existing=True,
    )
    scheduler.start()
