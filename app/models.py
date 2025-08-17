from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Boolean, SmallInteger, Numeric, ForeignKey, DateTime
from datetime import datetime, timezone

class Base(DeclarativeBase): pass

class Member(Base):
    __tablename__ = "members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, index=True)
    telegram_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)

class Card(Base):
    __tablename__ = "cards"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, index=True)
    best_day: Mapped[int] = mapped_column(SmallInteger)   # melhor dia
    due_day: Mapped[int] = mapped_column(SmallInteger)    # vencimento

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, index=True)

class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    total_amount: Mapped[float] = mapped_column(Numeric(12,2))
    installments_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # None para recorrente
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now(timezone.utc))

class Installment(Base):
    __tablename__ = "installments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id", ondelete="CASCADE"))
    installment_number: Mapped[int] = mapped_column(SmallInteger)
    amount: Mapped[float] = mapped_column(Numeric(12,2))
    statement_year: Mapped[int] = mapped_column(SmallInteger)
    statement_month: Mapped[int] = mapped_column(SmallInteger)


class Setting(Base):
    __tablename__ = "settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String, unique=True, index=True)
    value: Mapped[str] = mapped_column(String)
