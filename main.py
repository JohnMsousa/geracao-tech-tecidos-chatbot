"""
main.py — FastAPI app com webhook do Telegram.

Endpoints:
  POST /webhook    → recebe updates do Telegram
  GET  /health     → healthcheck
  GET  /set-webhook→ registra o webhook (chamar uma vez ao subir)
"""

import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response

from bot import process_message
from db import SessionLocal, init_db
from scheduler import start_scheduler

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    yield


app = FastAPI(title="Chatbot Geração Tech Tecidos", lifespan=lifespan)


@app.post("/webhook")
async def webhook(request: Request) -> dict:
    try:
        data = await request.json()
    except Exception:
        return {"ok": True}

    message = data.get("message") or data.get("edited_message")
    if not message:
        return {"ok": True}

    chat_id = str(message["chat"]["id"])
    text = message.get("text", "").strip()

    if not text:
        return {"ok": True}

    db = SessionLocal()
    try:
        await process_message(db, chat_id, text)
    except Exception as exc:
        # Nunca deixa o webhook falhar — Telegram para de enviar updates se retornar erro
        print(f"[ERRO] chat_id={chat_id}: {exc}")
    finally:
        db.close()

    return {"ok": True}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/set-webhook")
async def set_webhook() -> dict:
    if not TELEGRAM_TOKEN or not WEBHOOK_URL:
        return {"error": "TELEGRAM_TOKEN ou WEBHOOK_URL não configurados"}

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/setWebhook"
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json={"url": f"{WEBHOOK_URL}/webhook"})
    return resp.json()
