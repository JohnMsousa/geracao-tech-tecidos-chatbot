"""
polling.py — Modo polling: roda o bot sem precisar de servidor ou URL pública.

Como usar:
  python polling.py

O bot ficará ativo enquanto o script estiver rodando.
Pressione Ctrl+C para parar.
"""

import asyncio
import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

from db import SessionLocal, init_db
from bot import process_message
from scheduler import start_scheduler
from report import handle_report_command

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")


async def get_updates(offset: int | None) -> list[dict]:
    params = {"timeout": 30, "allowed_updates": ["message"]}
    if offset is not None:
        params["offset"] = offset
    async with httpx.AsyncClient(timeout=40) as client:
        resp = await client.get(f"{_API}/getUpdates", params=params)
        data = resp.json()
        return data.get("result", [])


async def handle_update(update: dict) -> None:
    message = update.get("message")
    if not message:
        return

    chat_id = str(message["chat"]["id"])
    text = message.get("text", "").strip()
    if not text:
        return

    # Comandos especiais
    if text.lower() in ("/start", "/início", "/inicio"):
        from db import SessionLocal as _SL
        from models import User
        _db = _SL()
        try:
            user = _db.query(User).filter(User.chat_id == chat_id).first()
            if user:
                user.state = "START"
                user.name = None
                user.phone = None
                user.email = None
                user.product_interest = None
                user.category_interest = None
                user.catalog_sent_at = None
                user.followup_sent_at = None
                _db.commit()
        finally:
            _db.close()
        text = "oi"

    if text.lower() == "/reiniciar":
        from db import SessionLocal as _SL
        from models import User
        _db = _SL()
        try:
            user = _db.query(User).filter(User.chat_id == chat_id).first()
            if user:
                user.state = "START"
                user.name = None
                user.phone = None
                user.email = None
                user.product_interest = None
                user.category_interest = None
                user.catalog_sent_at = None
                user.followup_sent_at = None
                _db.commit()
        finally:
            _db.close()
        text = "oi"

    if text == "/relatorio":
        if chat_id == ADMIN_CHAT_ID:
            await handle_report_command(chat_id)
        return

    db = SessionLocal()
    try:
        await process_message(db, chat_id, text)
    except Exception as exc:
        print(f"[ERRO] chat_id={chat_id}: {exc}")
    finally:
        db.close()


async def run_polling() -> None:
    if not TELEGRAM_TOKEN:
        print("❌ TELEGRAM_TOKEN não configurado no .env")
        sys.exit(1)

    print("✅ Bot iniciado em modo polling. Pressione Ctrl+C para parar.\n")
    init_db()
    start_scheduler()

    offset = None
    while True:
        try:
            updates = await get_updates(offset)
            for update in updates:
                offset = update["update_id"] + 1
                await handle_update(update)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[POLLING ERROR] {exc}")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(run_polling())
    except KeyboardInterrupt:
        print("\nBot encerrado.")
