"""
ver_leads.py — Mostra todos os leads salvos no terminal.
Uso: python ver_leads.py
"""

from dotenv import load_dotenv
load_dotenv()

from db import SessionLocal, init_db
from models import Lead

init_db()
db = SessionLocal()

leads = db.query(Lead).order_by(Lead.created_at.desc()).all()

if not leads:
    print("Nenhum lead salvo ainda.")
else:
    print(f"\n{'='*40}")
    print(f"  LEADS SALVOS ({len(leads)} total)")
    print(f"{'='*40}")
    for lead in leads:
        print(f"\n#{lead.id} — {lead.created_at.strftime('%d/%m/%Y %H:%M')}")
        print(f"  Nome:      {lead.name or '—'}")
        print(f"  Telefone:  {lead.phone or '—'}")
        print(f"  Produto:   {lead.product or '—'}")
        print(f"  Categoria: {lead.category or '—'}")
    print(f"\n{'='*40}\n")

db.close()
