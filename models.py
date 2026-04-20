from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base
from datetime import datetime

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    chat_id = Column(String, unique=True, nullable=False, index=True)
    name = Column(String)
    phone = Column(String)
    email = Column(String)
    state = Column(String, default="START", nullable=False)
    category_interest = Column(String)
    product_interest = Column(String)
    catalog_sent_at = Column(DateTime)
    followup_sent_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String)
    phone = Column(String)
    email = Column(String)
    product = Column(String)
    category = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
