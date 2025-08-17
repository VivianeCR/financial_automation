from pydantic import BaseModel
import os

class Settings(BaseModel):
    TELEGRAM_TOKEN: str = os.getenv("TELEGRAM_TOKEN","")
    ADMIN_USERNAMES: list[str] = [s.strip() for s in os.getenv("ADMIN_USERNAMES","").split(",") if s.strip()]
    ADMIN_CHAT_ID: str | None = os.getenv("ADMIN_CHAT_ID") or None

    DATABASE_URL: str = os.getenv("DATABASE_URL","postgresql+psycopg://postgres:postgres@db:5432/family")
    TIMEZONE: str = os.getenv("TIMEZONE","America/Belem")

    SEED_MEMBERS: list[str] = [s.strip() for s in os.getenv("SEED_MEMBERS","").split(",") if s.strip()]
    SEED_CARDS_RAW: str = os.getenv("SEED_CARDS","")
    SEED_CATEGORIES: list[str] = [s.strip() for s in os.getenv("SEED_CATEGORIES","").split(",") if s.strip()]

settings = Settings()
