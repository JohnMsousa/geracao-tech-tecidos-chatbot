"""
Testes do chatbot: utils e fluxo de estados.
"""

import sys
import os
import pytest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, User


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def make_user(db, chat_id="test_chat", state="START", **kwargs) -> User:
    from db import get_or_create_user
    user = get_or_create_user(db, chat_id)
    user.state = state
    for k, v in kwargs.items():
        setattr(user, k, v)
    db.commit()
    return user


# ── Testes de utils ───────────────────────────────────────────────────────────

class TestValidatePhone:
    def test_valid_11_digits(self):
        from utils import validate_phone
        assert validate_phone("11987654321") == "11987654321"

    def test_valid_10_digits(self):
        from utils import validate_phone
        assert validate_phone("1187654321") == "1187654321"

    def test_with_formatting(self):
        from utils import validate_phone
        assert validate_phone("(11) 98765-4321") == "11987654321"

    def test_too_short(self):
        from utils import validate_phone
        assert validate_phone("12345") is None

    def test_too_long(self):
        from utils import validate_phone
        assert validate_phone("119876543210") is None

    def test_empty(self):
        from utils import validate_phone
        assert validate_phone("") is None


class TestFormatPhone:
    def test_11_digits(self):
        from utils import format_phone
        assert format_phone("11987654321") == "(11) 98765-4321"

    def test_10_digits(self):
        from utils import format_phone
        assert format_phone("1187654321") == "(11) 8765-4321"


class TestDetectCategory:
    def test_canelado(self):
        from utils import detect_category
        assert detect_category("quero ver o canelado") == "canelado"

    def test_liganete(self):
        from utils import detect_category
        assert detect_category("me mostra liganete") == "liganete"

    def test_viscolycra(self):
        from utils import detect_category
        assert detect_category("quero viscolycra") == "viscolycra"

    def test_lancamentos(self):
        from utils import detect_category
        assert detect_category("ver lancamentos") == "lancamentos"

    def test_none(self):
        from utils import detect_category
        assert detect_category("olá tudo bem") is None


class TestUserSignals:
    def test_confirms(self):
        from utils import user_confirms
        assert user_confirms("sim, está correto") is True
        assert user_confirms("ok pode ser") is True

    def test_denies(self):
        from utils import user_denies
        assert user_denies("não, errado") is True
        assert user_denies("quero alterar") is True


# ── Testes de fluxo de estados ────────────────────────────────────────────────

@pytest.mark.asyncio
class TestBotFlow:

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_start_moves_to_showing_categories(self, mock_extract, mock_send, db):
        from bot import process_message
        await process_message(db, "chat1", "Olá")
        user = db.query(User).filter(User.chat_id == "chat1").first()
        assert user.state == "SHOWING_CATEGORIES"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.generate_response", return_value="Aqui está o catálogo!")
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_category_choice_sends_catalog(self, mock_extract, mock_gen, mock_send, db):
        from bot import process_message
        make_user(db, "chat2", state="SHOWING_CATEGORIES")
        await process_message(db, "chat2", "quero ver canelado")
        user = db.query(User).filter(User.chat_id == "chat2").first()
        assert user.category_interest == "canelado"
        assert user.state == "CATALOG_SENT"
        assert user.catalog_sent_at is not None

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "comprar", "product": None})
    async def test_buy_intent_moves_to_collecting_product(self, mock_extract, mock_send, db):
        from bot import process_message
        make_user(db, "chat3", state="CATALOG_SENT", category_interest="canelado")
        await process_message(db, "chat3", "quero comprar")
        user = db.query(User).filter(User.chat_id == "chat3").first()
        assert user.state == "COLLECTING_PRODUCT"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_product_collected_moves_to_collecting_name(self, mock_extract, mock_send, db):
        from bot import process_message
        make_user(db, "chat4", state="COLLECTING_PRODUCT", category_interest="canelado")
        await process_message(db, "chat4", "malha canelada")
        user = db.query(User).filter(User.chat_id == "chat4").first()
        assert user.product_interest == "malha canelada"
        assert user.state == "COLLECTING_NAME"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": "Ana", "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_name_collected_moves_to_collecting_phone(self, mock_extract, mock_send, db):
        from bot import process_message
        make_user(db, "chat5", state="COLLECTING_NAME", category_interest="canelado", product_interest="malha")
        await process_message(db, "chat5", "meu nome é Ana")
        user = db.query(User).filter(User.chat_id == "chat5").first()
        assert user.name == "Ana"
        assert user.state == "COLLECTING_PHONE"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_valid_phone_moves_to_confirming(self, mock_extract, mock_send, db):
        from bot import process_message
        make_user(db, "chat6", state="COLLECTING_PHONE", name="Ana", category_interest="canelado", product_interest="malha")
        await process_message(db, "chat6", "11987654321")
        user = db.query(User).filter(User.chat_id == "chat6").first()
        assert user.phone == "11987654321"
        assert user.state == "CONFIRMING"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_confirmation_saves_lead(self, mock_extract, mock_send, db):
        from bot import process_message
        from models import Lead
        make_user(db, "chat7", state="CONFIRMING", name="Ana", phone="11987654321",
                  category_interest="canelado", product_interest="malha")
        await process_message(db, "chat7", "sim, está correto")
        user = db.query(User).filter(User.chat_id == "chat7").first()
        assert user.state == "COMPLETED"
        lead = db.query(Lead).filter(Lead.user_id == user.id).first()
        assert lead is not None
        assert lead.name == "Ana"
        assert lead.phone == "11987654321"

    @patch("bot.send_message", new_callable=AsyncMock)
    @patch("bot.extract_data", return_value={"name": None, "phone": None, "category": None, "intent": "outro", "product": None})
    async def test_denial_resets_to_collecting_name(self, mock_extract, mock_send, db):
        from bot import process_message
        make_user(db, "chat8", state="CONFIRMING", name="Ana", phone="11987654321",
                  category_interest="canelado", product_interest="malha")
        await process_message(db, "chat8", "não, está errado")
        user = db.query(User).filter(User.chat_id == "chat8").first()
        assert user.state == "COLLECTING_NAME"
        assert user.name is None
        assert user.phone is None
