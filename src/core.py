import re
from datetime import date, datetime
from dateutil.relativedelta import relativedelta


CYCLE_UNITS = ("DAY", "WEEK", "MONTH", "YEAR")
PERIOD_UNITS = ("DAY", "WEEK", "MONTH", "YEAR")
CYCLE_ORDER = {None: 0, "DAY": 1, "WEEK": 2, "MONTH": 3, "YEAR": 4}


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    raise ValueError("日期格式錯誤")


def _shift(base_date, unit, count):
    if unit == "DAY":
        return base_date + relativedelta(days=count)
    if unit == "WEEK":
        return base_date + relativedelta(weeks=count)
    if unit == "MONTH":
        return base_date + relativedelta(months=count)
    if unit == "YEAR":
        return base_date + relativedelta(years=count)
    raise ValueError("週期單位錯誤")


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


def calc_next_billing_date(start_date, cycle_unit, cycle_interval, today):
    if cycle_unit not in CYCLE_UNITS:
        raise ValueError("週期單位錯誤")
    interval = int(cycle_interval)
    if interval < 1:
        raise ValueError("週期間隔必須大於 0")
    start = as_date(start_date)
    current = as_date(today)
    if start > current:
        return start.strftime("%Y-%m-%d")
    n = 1
    while True:
        candidate = _shift(start, cycle_unit, n * interval)
        if candidate >= current:
            return candidate.strftime("%Y-%m-%d")
        n += 1


def _count_occurrences(start_date, cycle_unit, cycle_interval, period, today):
    if cycle_unit not in CYCLE_UNITS or period not in PERIOD_UNITS:
        raise ValueError("週期或期間錯誤")
    interval = int(cycle_interval)
    if interval < 1:
        raise ValueError("週期間隔必須大於 0")
    start = as_date(start_date)
    current = as_date(today)

    if period == "DAY":
        n = 0 if start > current else 1
        count = 0
        while True:
            candidate = _shift(start, cycle_unit, n * interval)
            if candidate > current:
                break
            if candidate == current:
                count += 1
            n += 1
        return count

    future_end = _shift(current, period, 1)
    n = 0 if start > current else 1
    count = 0
    while True:
        candidate = _shift(start, cycle_unit, n * interval)
        if candidate > future_end:
            break
        if candidate > current:
            count += 1
        n += 1
    return count


def _single_in_window(start_date, period, today):
    if period not in PERIOD_UNITS:
        raise ValueError("期間錯誤")
    d = as_date(start_date)
    current = as_date(today)
    if period == "DAY":
        return d == current
    past_start = _shift(current, period, -1)
    return past_start < d <= current


def sum_net_single(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx.get("cycle_unit") is not None:
            continue
        if _single_in_window(tx["start_date"], period, today):
            total += int(tx["amount"])
    return total


def sum_net_subscription(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx.get("cycle_unit") is None:
            continue
        if int(tx.get("is_active", 0)) != 1:
            continue
        count = _count_occurrences(
            tx["start_date"],
            tx["cycle_unit"],
            tx.get("cycle_interval", 1),
            period,
            today,
        )
        if count:
            total += int(tx["amount"]) * count
    return total


def category_totals(transactions, period, today):
    expense = {}
    income = {}
    colors = {}

    for tx in transactions:
        cycle_unit = tx.get("cycle_unit")
        if cycle_unit is None:
            if not _single_in_window(tx["start_date"], period, today):
                continue
            amount = int(tx["amount"])
        else:
            if int(tx.get("is_active", 0)) != 1:
                continue
            count = _count_occurrences(
                tx["start_date"],
                cycle_unit,
                tx.get("cycle_interval", 1),
                period,
                today,
            )
            if not count:
                continue
            amount = int(tx["amount"]) * count

        category = tx.get("category_name") or "未分類"
        color = tx.get("color_hex") or "#95A5A6"
        colors[category] = color

        if amount < 0:
            expense[category] = expense.get(category, 0) + abs(amount)
        elif amount > 0:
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
        return row.get("necessity_stars")
    if sort_key == "title":
        return row.get("title")
    if sort_key == "amount":
        return row.get("amount")
    if sort_key == "cycle":
        return CYCLE_ORDER.get(row.get("cycle_unit"), 0)
    if sort_key == "start_date":
        return row.get("start_date")
    if sort_key == "next_billing_date":
        return row.get("display_next_billing")
    if sort_key == "category":
        return row.get("category_name")
    if sort_key == "status":
        is_active = int(row.get("is_active", 0))
        inactive = row.get("inactive_days")
        return (is_active, -1 if inactive is None else int(inactive))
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

    if sort_key in ("title", "start_date", "next_billing_date", "category"):
        filled.sort(key=lambda pair: str(pair[0]).lower(), reverse=descending)
    else:
        filled.sort(key=lambda pair: pair[0], reverse=descending)

    return [row for _, row in filled] + empty