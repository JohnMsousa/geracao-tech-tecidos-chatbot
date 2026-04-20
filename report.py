"""
report.py — Geração e envio de relatórios de leads.

Usado pelo scheduler (relatório diário) e pelo comando /relatorio no Telegram.
"""

import os
from datetime import date, datetime

from sqlalchemy.orm import Session

from bot import send_message
from db import SessionLocal, get_leads_today
from models import Lead

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")


def _format_report(leads: list[Lead], title: str) -> str:
    if not leads:
        return f"📊 {title}\n\nNenhum lead registrado."

    lines = [f"📊 *{title}*\n"]
    for i, lead in enumerate(leads, 1):
        lines.append(f"*{i}. {lead.name or 'Sem nome'}*")
        lines.append(f"📞 {lead.phone or '—'}")
        if lead.email:
            lines.append(f"✉️ {lead.email}")
        if lead.product:
            lines.append(f"🛍️ {lead.product}")
        if lead.category:
            lines.append(f"🏷️ {lead.category.capitalize()}")
        lines.append(f"🕐 {lead.created_at.strftime('%d/%m %H:%M')}")
        lines.append("")

    lines.append(f"Total: *{len(leads)}* lead(s)")
    return "\n".join(lines)


async def send_daily_report() -> None:
    """Chamado pelo scheduler todo dia às 20h."""
    if not ADMIN_CHAT_ID:
        return
    db = SessionLocal()
    try:
        leads = get_leads_today(db)
        title = f"Relatório diário — {datetime.now().strftime('%d/%m/%Y')}"
        text = _format_report(leads, title)
        await send_message(ADMIN_CHAT_ID, text, parse_mode="Markdown")
    finally:
        db.close()


async def handle_report_command(chat_id: str) -> None:
    """Chamado quando o admin envia /relatorio no Telegram."""
    db = SessionLocal()
    try:
        leads = get_leads_today(db)
        title = f"Leads de hoje — {date.today().strftime('%d/%m/%Y')}"
        text = _format_report(leads, title)
        await send_message(chat_id, text, parse_mode="Markdown")
    finally:
        db.close()
