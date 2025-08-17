from fastapi import FastAPI, HTTPException
from app.db.session import engine, SessionLocal
from app.models import Base, Member, Card, Category
from app.core.config import settings
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

app = FastAPI(title="Family Cards API")

@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/seed")
def seed():
    # only allow if running locally or no admins set (MVP); bot tem /seed com validação
    with SessionLocal() as db:
        # members
        for name in settings.SEED_MEMBERS:
            if not name: continue
            if not db.scalar(select(Member).where(Member.name==name)):
                db.add(Member(name=name))
        # categories
        for name in settings.SEED_CATEGORIES:
            if not name: continue
            if not db.scalar(select(Category).where(Category.name==name)):
                db.add(Category(name=name))
        # cards: formato "Nome:best:due;..."
        raw = settings.SEED_CARDS_RAW
        for part in raw.split(";"):
            part = part.strip()
            if not part: continue
            try:
                n,b,d = part.split(":")
                n = n.strip()
                b = int(b.strip())
                d = int(d.strip())
            except Exception:
                continue
            if not db.scalar(select(Card).where(Card.name==n)):
                db.add(Card(name=n, best_day=b, due_day=d))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(400, "Seed já aplicado ou dados duplicados.")
    return {"ok": True}
