
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

DATE_FMT = "%d-%m-%Y"  # DD-MM-AAAA

def parse_user_date(s: str) -> date:
    return datetime.strptime(s.strip(), DATE_FMT).date()

def format_user_date(d: date) -> str:
    return d.strftime(DATE_FMT)

def statement_month_for_purchase(purchase_date: date, best_day: int) -> tuple[int,int]:
    """
    Returns (year, month) of the statement where the purchase appears.
    If purchase day <= best_day -> same month; else -> next month.
    """
    if purchase_date.day <= int(best_day):
        return (purchase_date.year, purchase_date.month)
    nxt = purchase_date + relativedelta(months=1)
    return (nxt.year, nxt.month)

def due_day_to_payout(due_day: int) -> int:
    """1–19 → pay day 05; 20–31 → pay day 20"""
    return 5 if int(due_day) <= 19 else 20

def build_installments(total: float, n: int, first_stmt: tuple[int,int]):
    base = round(total / n, 2)
    parts = [base] * n
    diff = round(total - sum(parts), 2)
    parts[-1] = round(parts[-1] + diff, 2)
    y, m = first_stmt
    out = []
    for i in range(n):
        out.append({"installment_number": i+1, "amount": parts[i], "year": y, "month": m})
        d = datetime(y, m, 1) + relativedelta(months=1)
        y, m = d.year, d.month
    return out
