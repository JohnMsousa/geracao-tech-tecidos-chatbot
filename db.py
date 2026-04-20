import os
from datetime import date, datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from models import Base, User, Lead

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chatbot.db")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_or_create_user(db: Session, chat_id: str) -> User:
    user = db.query(User).filter(User.chat_id == chat_id).first()
    if not user:
        user = User(chat_id=chat_id, state="START")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def save_lead(db: Session, user: User) -> Lead:
    lead = Lead(
        user_id=user.id,
        name=user.name,
        phone=user.phone,
        email=user.email,
        product=user.product_interest,
        category=user.category_interest,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def get_leads_today(db: Session) -> list[Lead]:
    today_start = datetime.combine(date.today(), datetime.min.time())
    return db.query(Lead).filter(Lead.created_at >= today_start).all()


def get_users_pending_followup(db: Session, cutoff: datetime) -> list[User]:
    return (
        db.query(User)
        .filter(
            User.state == "CATALOG_SENT",
            User.catalog_sent_at <= cutoff,
            User.followup_sent_at == None,  # noqa: E711
        )
        .all()
    )
