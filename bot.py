"""
bot.py — Máquina de estados do chatbot.

Mensagens críticas do fluxo são FIXAS (não dependem do LLM).
LLM é usado apenas para responder dúvidas e conversa livre.

Fluxo:
  START → SHOWING_CATEGORIES → CATALOG_SENT → COLLECTING_PRODUCT
        → COLLECTING_NAME → COLLECTING_PHONE → CONFIRMING → COMPLETED
"""

import os
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from db import get_or_create_user, save_lead
from llm import extract_data, generate_response
from models import User
from utils import (
    detect_category,
    format_phone,
    is_farewell,
    user_confirms,
    user_denies,
    validate_phone,
)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
_TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

CATALOG_LINKS: dict[str, str] = {
    "canelado":   os.getenv("CATALOG_CANELADO",   "https://www.pontodotecido.com.br/malhas/canelados"),
    "liganete":   os.getenv("CATALOG_LIGANETE",   "https://www.pontodotecido.com.br/malhas/liganete"),
    "viscolycra": os.getenv("CATALOG_VISCOLYCRA", "https://www.pontodotecido.com.br/malhas/viscolycra"),
    "lancamentos":os.getenv("CATALOG_LANCAMENTOS","https://www.pontodotecido.com.br/lancamentos"),
}

# ── Mensagens fixas (não dependem do LLM) ────────────────────────────────────

MSG_GREETING = (
    "Olá! Sou a Iara, da Geração Tech Tecidos 😊\n"
    "Em que posso ajudar você hoje?"
)

MSG_CATEGORIES = (
    "Trabalhamos com:\n\n"
    "🧵 Canelado\n"
    "💪 Liganete\n"
    "✨ Viscolycra\n"
    "🆕 Lançamentos\n\n"
    "Qual te interessa? 😊"
)

MSG_CATALOG_SENT = {
    "canelado":    "Aqui está o catálogo de Canelado 🧵",
    "liganete":    "Aqui está o catálogo de Liganete 💪",
    "viscolycra":  "Aqui está o catálogo de Viscolycra ✨",
    "lancamentos": "Aqui estão os Lançamentos 🆕",
}

MSG_ASK_PRODUCT  = "Qual produto você gostou? 😊"
MSG_ASK_NAME     = "Para finalizar, qual é o seu nome?"
MSG_ASK_PHONE    = "Ótimo! Me passa seu telefone com DDD? 📞"
MSG_INVALID_PHONE= "Não consegui identificar o número. Me passa com DDD, ex: 11 98765-4321 😊"
MSG_COMPLETED    = "Pedido registrado! Nossa equipe vai entrar em contato em breve. Obrigada! 🙌"


# ── Telegram ──────────────────────────────────────────────────────────────────

async def send_message(chat_id: str, text: str, parse_mode: str | None = None) -> None:
    payload: dict = {"chat_id": chat_id, "text": text}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(f"{_TELEGRAM_API}/sendMessage", json=payload)


# ── Entry point ───────────────────────────────────────────────────────────────

async def process_message(db: Session, chat_id: str, text: str) -> None:
    user = get_or_create_user(db, chat_id)
    extracted = extract_data(text)

    # Despedida — detectada por palavras-chave, não pelo LLM
    if is_farewell(text) and user.state != "CONFIRMING":
        name = f" {user.name}" if user.name else ""
        user.state = "SHOWING_CATEGORIES"
        user.name = None
        user.phone = None
        user.product_interest = None
        user.category_interest = None
        user.catalog_sent_at = None
        user.followup_sent_at = None
        db.commit()
        await send_message(chat_id, f"Foi um prazer{name}! Se precisar, estamos à disposição 😊")
        return

    reply = await _dispatch(db, user, text, extracted)
    if reply:
        await send_message(chat_id, reply)


# ── Dispatcher ────────────────────────────────────────────────────────────────

async def _dispatch(db: Session, user: User, text: str, extracted: dict) -> str | None:
    handlers = {
        "START":               _handle_start,
        "SHOWING_CATEGORIES":  _handle_showing_categories,
        "CATALOG_SENT":        _handle_catalog_sent,
        "COLLECTING_PRODUCT":  _handle_collecting_product,
        "COLLECTING_NAME":     _handle_collecting_name,
        "COLLECTING_PHONE":    _handle_collecting_phone,
        "CONFIRMING":          _handle_confirming,
        "COMPLETED":           _handle_completed,
    }
    handler = handlers.get(user.state)
    if handler is None:
        user.state = "START"
        db.commit()
        return await _handle_start(db, user, text, extracted)
    return await handler(db, user, text, extracted)


# ── Handlers ──────────────────────────────────────────────────────────────────

async def _handle_start(db: Session, user: User, text: str, extracted: dict) -> str:
    user.state = "SHOWING_CATEGORIES"
    db.commit()
    return MSG_GREETING


async def _handle_showing_categories(db: Session, user: User, text: str, extracted: dict) -> str:
    category = detect_category(text)

    if category:
        user.category_interest = category
        user.state = "CATALOG_SENT"
        user.catalog_sent_at = datetime.utcnow()
        user.followup_sent_at = None
        db.commit()
        return f"{MSG_CATALOG_SENT[category]}\n\n🔗 {CATALOG_LINKS[category]}"

    # Dúvida ou conversa livre — LLM responde e mostra categorias
    llm_reply = generate_response(_ctx(user), text,
        "Responda brevemente a mensagem do cliente em 1 linha. Não liste categorias.")
    return f"{llm_reply}\n\n{MSG_CATEGORIES}"


async def _handle_catalog_sent(db: Session, user: User, text: str, extracted: dict) -> str:
    category = detect_category(text)
    intent   = extracted.get("intent", "outro")
    product  = extracted.get("product")

    # Quer ver outra categoria
    if category and category != user.category_interest:
        user.category_interest = category
        user.catalog_sent_at = datetime.utcnow()
        user.followup_sent_at = None
        db.commit()
        return f"{MSG_CATALOG_SENT[category]}\n\n🔗 {CATALOG_LINKS[category]}"

    # Quer comprar ou mencionou produto
    if intent == "comprar" or product:
        if product:
            user.product_interest = product
            db.commit()
        user.state = "COLLECTING_PRODUCT"
        db.commit()
        return MSG_ASK_PRODUCT

    # Dúvida — LLM responde
    if intent == "duvida":
        return generate_response(_ctx(user), text,
            "Responda a dúvida do cliente em 1 linha. Não invente produtos.")

    # Qualquer outra coisa — pede para escolher um produto
    user.state = "COLLECTING_PRODUCT"
    db.commit()
    return MSG_ASK_PRODUCT


async def _handle_collecting_product(db: Session, user: User, text: str, extracted: dict) -> str:
    product = extracted.get("product") or (text.strip() if len(text.strip()) >= 2 else None)

    if product:
        user.product_interest = product
        user.state = "COLLECTING_NAME"
        db.commit()
        return MSG_ASK_NAME

    return MSG_ASK_PRODUCT


async def _handle_collecting_name(db: Session, user: User, text: str, extracted: dict) -> str:
    name = extracted.get("name")
    if not name:
        raw = text.strip()
        if 2 <= len(raw) <= 60 and not any(c.isdigit() for c in raw):
            name = raw.title()

    if name:
        user.name = name
        user.state = "COLLECTING_PHONE"
        db.commit()
        return MSG_ASK_PHONE

    return MSG_ASK_NAME


async def _handle_collecting_phone(db: Session, user: User, text: str, extracted: dict) -> str:
    raw_phone = extracted.get("phone") or text
    validated = validate_phone(str(raw_phone))

    if validated:
        user.phone = validated
        user.state = "CONFIRMING"
        db.commit()
        return _build_summary(user)

    return MSG_INVALID_PHONE


def _build_summary(user: User) -> str:
    return (
        "Perfeito! Confirma os dados abaixo?\n\n"
        f"👤 Nome: {user.name}\n"
        f"📞 Telefone: {format_phone(user.phone) if user.phone else '—'}\n"
        f"🛍️ Produto: {user.product_interest or '—'}\n"
        f"🏷️ Categoria: {(user.category_interest or '—').capitalize()}\n\n"
        "Está tudo certo? (sim / não)"
    )


async def _handle_confirming(db: Session, user: User, text: str, extracted: dict) -> str:
    if user_confirms(text):
        save_lead(db, user)
        user.state = "COMPLETED"
        db.commit()
        return MSG_COMPLETED

    if user_denies(text):
        user.state = "COLLECTING_NAME"
        user.name = None
        user.phone = None
        db.commit()
        return MSG_ASK_NAME

    return _build_summary(user)


async def _handle_completed(db: Session, user: User, text: str, extracted: dict) -> str:
    # Qualquer mensagem após finalizar reinicia o atendimento
    user.state = "SHOWING_CATEGORIES"
    user.name = None
    user.phone = None
    user.product_interest = None
    user.category_interest = None
    user.catalog_sent_at = None
    user.followup_sent_at = None
    db.commit()
    return MSG_GREETING


# ── Context ───────────────────────────────────────────────────────────────────

def _ctx(user: User) -> str:
    parts = [f"Estado: {user.state}"]
    if user.name:
        parts.append(f"Nome: {user.name}")
    if user.phone:
        parts.append(f"Telefone: {format_phone(user.phone)}")
    if user.category_interest:
        parts.append(f"Categoria: {user.category_interest}")
    if user.product_interest:
        parts.append(f"Produto: {user.product_interest}")
    return "\n".join(parts)


# ── Follow-up ─────────────────────────────────────────────────────────────────

async def send_followup(db: Session, user: User) -> None:
    reply = generate_response(_ctx(user), "",
        "Faça um follow-up perguntando se conseguiu acessar o catálogo. Uma linha só.")
    await send_message(user.chat_id, reply)
    user.followup_sent_at = datetime.utcnow()
    db.commit()
