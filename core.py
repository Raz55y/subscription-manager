import re
from datetime import date, datetime
from itertools import takewhile
from dateutil.relativedelta import relativedelta


CYCLE_UNITS = ("DAY", "WEEK", "MONTH", "YEAR")
CYCLE_ORDER = {None: 0, "DAY": 1, "WEEK": 2, "MONTH": 3, "YEAR": 4}


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    raise ValueError("日期格式錯誤")


def shift(day, unit, count):
    return day + relativedelta(**{unit.lower() + "s": count})


def normalize_amount(kind, raw):
    if kind not in ("EXPENSE", "INCOME"):
        raise ValueError("類型必須是支出或收入")
    if isinstance(raw, bool):
        raise ValueError("金額必須是大於 0 的整數")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if not text or not re.fullmatch(r"\d+", text):
            raise ValueError("金額必須是大於 0 的整數")
        value = int(text)
    else:
        raise ValueError("金額必須是大於 0 的整數")
    if value <= 0:
        raise ValueError("金額必須是大於 0 的整數")
    return -value if kind == "EXPENSE" else value


def billing_dates(start, unit, interval, today):
    start = as_date(start)
    today = as_date(today)
    n = 0 if start > today else 1
    while True:
        yield shift(start, unit, n * interval)
        n += 1


def calc_next_billing_date(start_date, cycle_unit, cycle_interval, today):
    today = as_date(today)
    dates = billing_dates(start_date, cycle_unit, cycle_interval, today)
    return next(d for d in dates if d >= today).isoformat()


def window_amount(tx, period, today):
    today = as_date(today)
    if tx["cycle_unit"] is None:
        day = as_date(tx["start_date"])
        inside = day == today if period == "DAY" else shift(today, period, -1) < day <= today
        return tx["amount"] if inside else 0
    if not tx["is_active"]:
        return 0
    if period == "DAY":
        due = calc_next_billing_date(
            tx["start_date"], tx["cycle_unit"], tx["cycle_interval"], today
        )
        return tx["amount"] if due == today.isoformat() else 0
    end = shift(today, period, 1)
    dates = billing_dates(tx["start_date"], tx["cycle_unit"], tx["cycle_interval"], today)
    return tx["amount"] * sum(d > today for d in takewhile(lambda d: d <= end, dates))


def sum_net_single(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx["cycle_unit"] is None:
            total += window_amount(tx, period, today)
    return total


def sum_net_subscription(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx["cycle_unit"] is None or tx["amount"] >= 0:
            continue
        total += window_amount(tx, period, today)
    return total


def category_totals(transactions, period, today):
    expense = {}
    income = {}
    colors = {}

    for tx in transactions:
        amount = window_amount(tx, period, today)
        if amount == 0:
            continue
        category = tx["category_name"]
        colors[category] = tx["color_hex"]
        if amount < 0:
            expense[category] = expense.get(category, 0) + abs(amount)
        else:
            income[category] = income.get(category, 0) + amount

    return {
        "expense": [
            {"label": label, "amount": value, "color": colors.get(label, "#95A5A6")}
            for label, value in expense.items()
        ],
        "income": [
            {"label": label, "amount": value, "color": colors.get(label, "#95A5A6")}
            for label, value in income.items()
        ],
    }


def analyze_alerts(transactions, today):
    current = as_date(today)
    result = []

    for tx in transactions:
        item = dict(tx)
        cycle_unit = item.get("cycle_unit")
        is_active = int(item.get("is_active", 0)) == 1
        amount = int(item.get("amount", 0))
        stars = int(item.get("necessity_stars", 5))

        next_billing = None
        is_urgent = False
        is_leakage = False
        inactive_days = None

        if cycle_unit is not None and is_active:
            next_billing = calc_next_billing_date(
                item["start_date"],
                cycle_unit,
                item.get("cycle_interval", 1),
                current,
            )
            if amount < 0:
                days_left = (as_date(next_billing) - current).days
                if days_left <= 3:
                    is_urgent = True
                if stars <= 2:
                    is_leakage = True

        if not is_active and item.get("deactivated_date"):
            inactive_days = max(0, (current - as_date(item["deactivated_date"])).days)

        if is_active:
            status_text = "啟用中"
        else:
            status_text = f"已停用（閒置 {inactive_days} 天）" if inactive_days is not None else "已停用"

        item["display_next_billing"] = next_billing
        item["is_urgent"] = is_urgent
        item["is_leakage"] = is_leakage
        item["inactive_days"] = inactive_days
        item["status_text"] = status_text
        item["row_tag"] = "urgent" if is_urgent else ("leakage" if is_leakage else "")

        result.append(item)

    return result


def _sort_value(row, sort_key):
    if sort_key == "stars":
        return row["necessity_stars"]
    if sort_key == "title":
        return row["title"].lower()
    if sort_key == "amount":
        return row["amount"]
    if sort_key == "cycle":
        return CYCLE_ORDER[row["cycle_unit"]]
    if sort_key == "start_date":
        return row["start_date"]
    if sort_key == "next_billing_date":
        return row["display_next_billing"]
    if sort_key == "category":
        return row["category_name"].lower()
    if sort_key == "status":
        inactive = row["inactive_days"]
        return (row["is_active"], -1 if inactive is None else inactive)
    raise ValueError("不支援的排序欄位")


def sort_rows(rows, sort_key, descending=False):
    filled = []
    empty = []
    for row in rows:
        value = _sort_value(row, sort_key)
        if value is None or value == "":
            empty.append(row)
        else:
            filled.append((value, row))
    filled.sort(key=lambda pair: pair[0], reverse=descending)
    return [row for _, row in filled] + empty