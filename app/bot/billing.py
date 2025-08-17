from datetime import date, datetime
from dateutil.relativedelta import relativedelta

def statement_base_year_month(purchased_at: date, best_day: int):
    base = purchased_at.replace(day=1)
    if purchased_at.day > best_day:
        base = base + relativedelta(months=1)
    return base.year, base.month

def generate_installments(total: float, n: int):
    base = round(total / n, 2)
    arr = [base] * n
    diff = round(total - sum(arr), 2)
    arr[-1] = round(arr[-1] + diff, 2)
    return arr

def schedule_months(purchased_at: date, best_day: int, n: int):
    y, m = statement_base_year_month(purchased_at, best_day)
    months = []
    for i in range(n):
        d = date(y, m, 1) + relativedelta(months=i)
        months.append((d.year, d.month))
    return months

def repasse_day(due_day: int) -> int:
    # vencimento 1–19 → repasse dia 5; 20–31 → repasse dia 20
    return 5 if 1 <= due_day <= 19 else 20
