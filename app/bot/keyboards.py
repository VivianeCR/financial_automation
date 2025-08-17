
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton

def list_keyboard(items: list[tuple[str, str]], cols: int = 2):
    kb = InlineKeyboardBuilder()
    for text, data in items:
        kb.add(InlineKeyboardButton(text=text, callback_data=data))
    kb.adjust(cols)
    return kb.as_markup()

def owners_keyboard(owners: list[str]):
    return list_keyboard([(o, f"owner:{o}") for o in owners], cols=2)

def cards_keyboard(cards: list[str]):
    return list_keyboard([(c, f"card:{c}") for c in cards], cols=2)

def categories_keyboard(categories: list[str]):
    return list_keyboard([(c, f"cat:{c}") for c in categories], cols=2)

def months_keyboard(year: int):
    months = ["JAN","FEV","MAR","ABR","MAI","JUN","JUL","AGO","SET","OUT","NOV","DEZ"]
    return list_keyboard([(m, f"month:{year}:{i+1}") for i,m in enumerate(months)], cols=3)

def years_keyboard(start: int, end: int):
    return list_keyboard([(str(y), f"year:{y}") for y in range(start, end+1)], cols=4)

def yesno_keyboard(prefix="yn"):
    return list_keyboard([("Sim ✅", f"{prefix}:yes"), ("Não ❌", f"{prefix}:no")], cols=2)
