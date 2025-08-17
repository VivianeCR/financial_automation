import asyncio, logging, sys
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Member, Card, Category, Purchase, Installment, Setting
from app.bot.keyboards import owners_keyboard, cards_keyboard, categories_keyboard, months_keyboard, years_keyboard, list_keyboard
from app.bot.utils import statement_month_for_purchase, build_installments, due_day_to_payout

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()

# --- Admin usernames from DB or env ---
def get_admin_usernames() -> set[str]:
    db = SessionLocal()
    try:
        row = db.scalar(select(Setting).where(Setting.key=="ADMIN_USERNAMES"))
        if row:
            return set(row.value.split(","))
        return set(settings.ADMIN_USERNAMES)
    finally:
        db.close()

def is_admin(username: str | None) -> bool:
    return bool(username) and username in get_admin_usernames()

# --- /seed (admin only) ---
@dp.message(Command("seed"))
async def cmd_seed(m: Message):
    if not is_admin(m.from_user.username):
        await m.answer("⛔ Apenas admin pode rodar /seed.")
        return
    db = SessionLocal()
    try:
        # members
        for name in settings.SEED_MEMBERS:
            if not db.scalar(select(Member).where(Member.name==name)):
                db.add(Member(name=name))
        # categories
        for name in settings.SEED_CATEGORIES:
            if not db.scalar(select(Category).where(Category.name==name)):
                db.add(Category(name=name))
        # cards - formato: Nome|best=7|due=15, Outro|best=10|due=25
        for chunk in [c for c in settings.SEED_CARDS_RAW.split(",") if c.strip()]:
            name = chunk.split("|")[0].strip()
            parts = {k.strip():v.strip() for k,v in (p.split("=") for p in chunk.split("|")[1:])}
            best = int(parts.get("best", "7"))
            due = int(parts.get("due", "20"))
            if not db.scalar(select(Card).where(Card.name==name)):
                db.add(Card(name=name, best_day=best, due_day=due))
        db.commit()
        await m.answer("🌱 Seed aplicado com sucesso!")
    except IntegrityError:
        db.rollback()
        await m.answer("⚠️ Seed já aplicado ou dados duplicados.")
    finally:
        db.close()

# --- /compra flow (inline keyboards + parcelas visíveis) ---
class Compra(StatesGroup):
    dono = State()
    cartao = State()
    categoria = State()
    valor = State()
    parcelas = State()
    confirm = State()

@dp.message(Command("compra"))
async def cmd_compra(m: Message, state: FSMContext):
    db = SessionLocal()
    try:
        owners = [r.name for r in db.execute(select(Member)).scalars().all()]
        await state.set_state(Compra.dono)
        await m.answer("👤 Quem é o dono da compra?", reply_markup=owners_keyboard(owners))
    finally:
        db.close()

@dp.callback_query(F.data.startswith("owner:"), Compra.dono)
async def choose_owner(cq: CallbackQuery, state: FSMContext):
    owner = cq.data.split(":",1)[1]
    await state.update_data(owner=owner)
    db = SessionLocal()
    try:
        cards = [r.name for r in db.execute(select(Card)).scalars().all()]
        await cq.message.edit_text(f"💳 Cartão para {owner}:", reply_markup=cards_keyboard(cards))
    finally:
        db.close()
    await state.set_state(Compra.cartao)
    await cq.answer()

@dp.callback_query(F.data.startswith("card:"), Compra.cartao)
async def choose_card(cq: CallbackQuery, state: FSMContext):
    card = cq.data.split(":",1)[1]
    await state.update_data(card=card)
    db = SessionLocal()
    try:
        cats = [r.name for r in db.execute(select(Category)).scalars().all()]
        await cq.message.edit_text("🏷️ Categoria:", reply_markup=categories_keyboard(cats))
    finally:
        db.close()
    await state.set_state(Compra.categoria)
    await cq.answer()

@dp.callback_query(F.data.startswith("cat:"), Compra.categoria)
async def choose_category(cq: CallbackQuery, state: FSMContext):
    cat = cq.data.split(":",1)[1]
    await state.update_data(category=cat)
    await cq.message.edit_text("💰 Informe o valor total (aceita vírgula ou ponto):")
    await state.set_state(Compra.valor)
    await cq.answer()

@dp.message(Compra.valor)
async def enter_value(m: Message, state: FSMContext):
    txt = m.text.replace("R$","").replace(",",".")
    try:
        total = round(float(txt), 2)
        await state.update_data(total=total)
    except Exception:
        await m.answer("❗ Valor inválido. Ex: 123.45")
        return
    await m.answer("🔢 Informe a quantidade de parcelas (1–36) ou envie 'rec' para Recorrente 🔁:")
    await state.set_state(Compra.parcelas)

@dp.message(Compra.parcelas)
async def enter_installments(m: Message, state: FSMContext):
    data = await state.get_data()
    db = SessionLocal()
    try:
        card = db.scalar(select(Card).where(Card.name==data['card']))
        today = m.date.date()
        stmt_y, stmt_m = statement_month_for_purchase(today, card.best_day)

        if m.text.strip().lower().startswith("rec"):
            per = float(data['total'])
            msg = (f"🔁 Recorrente\n"
                   f"👤 Dono: {data['owner']}\n💳 Cartão: {data['card']}\n🏷️ Categoria: {data['category']}\n"
                   f"💵 Valor mensal: R$ {per:.2f} \n"
                   f"🗓️ Primeira fatura: {stmt_m:02d}/{stmt_y} \n"
                   f"📤 Repasse: dia {5 if card.due_day <= 19 else 20} \n\n"
                   f"Confirmar?")
            kb = list_keyboard([("Confirmar ✅","confirm:rec"),("Cancelar ❌","confirm:cancel")], cols=2)
            await state.update_data(is_rec=True, stmt_y=stmt_y, stmt_m=stmt_m)
            await m.answer(msg, reply_markup=kb)
            await state.set_state(Compra.confirm)
            return

        try:
            n = int(m.text.strip())
            assert 1 <= n <= 36
        except Exception:
            await m.answer("❗ Parcelas inválidas (1–36) ou 'rec'.")
            return

        from app.bot.utils import build_installments
        installments = build_installments(float(data['total']), n, (stmt_y, stmt_m))
        last = installments[-1]
        per = installments[0]['amount']
        msg = (f"🧾 Compra Parcelada\n"
               f"👤 Dono: {data['owner']}\n💳 Cartão: {data['card']}\n🏷️ Categoria: {data['category']}\n"
               f"💵 Total: R$ {float(data['total']):.2f}\n"
               f"🔢 Parcelas: {n} × R$ {per:.2f} 💡\n"
               f"🗓️ 1ª fatura: {stmt_m:02d}/{stmt_y} • Última: {last['month']:02d}/{last['year']}\n"
               f"📤 Repasse: dia {5 if card.due_day <= 19 else 20}\n\n"
               f"Confirmar?")
        kb = list_keyboard([("Confirmar ✅","confirm:parcelada"),("Cancelar ❌","confirm:cancel")], cols=2)
        await state.update_data(n=n, installments=installments, is_rec=False, stmt_y=stmt_y, stmt_m=stmt_m)
        await m.answer(msg, reply_markup=kb)
        await state.set_state(Compra.confirm)
    finally:
        db.close()

@dp.callback_query(F.data.startswith("confirm:"), Compra.confirm)
async def confirm_purchase(cq: CallbackQuery, state: FSMContext):
    _, kind = cq.data.split(":",1)
    if kind == "cancel":
        await state.clear()
        await cq.message.edit_text("❌ Cancelado.")
        await cq.answer()
        return

    data = await state.get_data()
    db = SessionLocal()
    try:
        member = db.scalar(select(Member).where(Member.name==data['owner']))
        card = db.scalar(select(Card).where(Card.name==data['card']))
        category = db.scalar(select(Category).where(Category.name==data['category']))
        from datetime import datetime, timezone as tz
        p = Purchase(
            member_id=member.id, card_id=card.id, category_id=category.id,
            total_amount=float(data['total']),
            installments_count=None if data.get('is_rec') else int(data.get('n', 1)),
            is_recurring=bool(data.get('is_rec')),
            purchased_at=datetime.now(tz.utc)
        )
        db.add(p); db.flush()

        if data.get('is_rec'):
            y,m = data['stmt_y'], data['stmt_m']
            db.add(Installment(purchase_id=p.id, installment_number=1, amount=float(data['total']),
                               statement_year=y, statement_month=m))
        else:
            for inst in data['installments']:
                db.add(Installment(purchase_id=p.id, installment_number=inst['installment_number'],
                                   amount=inst['amount'], statement_year=inst['year'], statement_month=inst['month']))
        db.commit()
        await cq.message.edit_text("✅ Compra registrada com sucesso!")
        await state.clear()
    finally:
        db.close()
    await cq.answer()

# --- /resumo (menus de ano/mês + dono/total geral) ---
@dp.message(Command("resumo"))
async def cmd_resumo(m: Message):
    from datetime import datetime
    y = datetime.utcnow().year
    await m.answer("📅 Escolha o ano:", reply_markup=years_keyboard(y-2, y+1))

@dp.callback_query(F.data.startswith("year:"))
async def choose_year(cq: CallbackQuery):
    y = int(cq.data.split(":")[1])
    await cq.message.edit_text(f"📅 Ano {y}. Agora escolha o mês:", reply_markup=months_keyboard(y))
    await cq.answer()

@dp.callback_query(F.data.startswith("month:"))
async def choose_month(cq: CallbackQuery):
    _, y, m = cq.data.split(":")
    y, m = int(y), int(m)
    db = SessionLocal()
    try:
        owners = [r.name for r in db.execute(select(Member)).scalars().all()]
    finally:
        db.close()
    items = [(f"👤 {o}", f"sum:{y}:{m}:owner:{o}") for o in owners]
    items.append(("🧮 Total Geral", f"sum:{y}:{m}:owner:__ALL__"))
    await cq.message.edit_text(f"🧾 Resumo {m:02d}/{y} — selecione dono ou Total Geral:", 
                               reply_markup=list_keyboard(items, cols=2))
    await cq.answer()

@dp.callback_query(F.data.startswith("sum:"))
async def show_summary(cq: CallbackQuery):
    _, y, m, _, owner = cq.data.split(":")
    y, m = int(y), int(m)
    db = SessionLocal()
    try:
        q = (select(Category.name, func.coalesce(func.sum(Installment.amount),0))
             .join(Purchase, Purchase.category_id==Category.id)
             .join(Installment, Installment.purchase_id==Purchase.id)
             .where(Installment.statement_year==y, Installment.statement_month==m)
             .group_by(Category.name))
        if owner != "__ALL__":
            member = db.scalar(select(Member).where(Member.name==owner))
            q = q.where(Purchase.member_id==member.id)
        rows = db.execute(q).all()
        total = float(sum(float(x[1]) for x in rows)) if rows else 0.0
        lines = [f"📅 {m:02d}/{y} — {'Total Geral' if owner=='__ALL__' else 'Dono: ' + owner}"]
        for name, amt in rows:
            lines.append(f"• {name}: R$ {float(amt):.2f}")
        lines.append(f"— Total: R$ {total:.2f}")
        await cq.message.edit_text("\n".join(lines))
    finally:
        db.close()
    await cq.answer()

# --- /config (admin) ---
@dp.message(Command("config"))
async def cmd_config(m: Message):
    if not is_admin(m.from_user.username):
        await m.answer("⛔ Apenas admin pode usar /config.")
        return
    txt = m.text.strip()
    parts = txt.split(maxsplit=2)
    db = SessionLocal()
    try:
        if len(parts)==1 or parts[1].lower()=="get":
            rows = db.execute(select(Setting)).scalars().all()
            if not rows:
                await m.answer("⚙️ Sem configs salvas.")
            else:
                await m.answer("⚙️ Configs:\n" + "\n".join([f"{r.key}={r.value}" for r in rows]))
            return
        if parts[1].lower()=="set" and len(parts)==3:
            kv = parts[2]
            if "=" not in kv:
                await m.answer("Use: /config set CHAVE=VALOR")
            else:
                k,v = kv.split("=",1)
                existing = db.scalar(select(Setting).where(Setting.key==k))
                if existing:
                    existing.value = v
                else:
                    db.add(Setting(key=k, value=v))
                db.commit()
                await m.answer(f"✅ {k} atualizado.")
            return
        await m.answer("Comandos: /config get | /config set CHAVE=VALOR")
    finally:
        db.close()

# --- /stoprec placeholder ---
@dp.message(Command("stoprec"))
async def cmd_stoprec(m: Message):
    await m.answer("🛑 Em breve: encerrar recorrente por ID.")

async def main():
    if not settings.TELEGRAM_TOKEN:
        print("Missing TELEGRAM_TOKEN in env")
        sys.exit(1)
    bot = Bot(token=settings.TELEGRAM_TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
