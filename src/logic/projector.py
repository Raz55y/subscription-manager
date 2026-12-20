# ==============================================================================
# 【大標題 1】週期推演與日期計算引擎
# ------------------------------------------------------------------------------
# 作用：集中所有日期錨點遞推、所選週期累積推演、圓餅分類彙總。
# 邊界（允許）：純計算，接受 list/dict，回傳字串與彙總資料。
# 邊界（嚴禁）：不可 import sqlite3；不可 import tkinter/matplotlib。
# ==============================================================================
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

UNIT_KEY_MAP = {"DAY": "days", "WEEK": "weeks", "MONTH": "months", "YEAR": "years"}
PERIOD_DAYS = {"DAY": 1, "WEEK": 7, "MONTH": 30, "YEAR": 365}


# --- 小標題：parse_date ---
# 作用：將 YYYY-MM-DD 或 date 物件轉成 date；格式錯誤拋 ValueError
def parse_date(value):
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def _fmt_num(v):
    return f"{int(round(v)):,}" if abs(v - round(v)) < 1e-9 else f"{v:,.2f}"


def _fmt_signed(v):
    if abs(v - round(v)) < 1e-9:
        iv = int(round(v))
        return f"+{iv:,}" if iv > 0 else f"{iv:,}"
    return f"{v:+,.2f}"


# --- 小標題：calc_next_billing_date ---
# 作用：以 start_date 為錨點，防月底偏移，自動滾到 >= today 最近一次扣款日
def calc_next_billing_date(start_date_str, cycle_unit, cycle_interval=1, today=None):
    if today is None:
        today = date.today()
    else:
        today = parse_date(today)
    if cycle_unit not in UNIT_KEY_MAP:
        raise ValueError("週期單位不合法")
    base = parse_date(start_date_str)
    key = UNIT_KEY_MAP[cycle_unit]
    interval = max(1, int(cycle_interval or 1))
    # 針對行：一律用原始 base 加 k 倍 relativedelta，禁止拿上次結果當錨點
    if base >= today:
        return base + relativedelta(**{key: interval})
    nxt = base
    while nxt < today:
        nxt = nxt + relativedelta(**{key: interval})
    return nxt


# --- 小標題：count_occurrences ---
# 作用：計算某週期項目在 [today, today+N天] 內會發生幾次
def count_occurrences(start_date_str, cycle_unit, cycle_interval, period_key, today):
    if cycle_unit not in UNIT_KEY_MAP or period_key not in PERIOD_DAYS:
        return 0
    end_date = today + timedelta(days=PERIOD_DAYS[period_key])
    base = parse_date(start_date_str)
    key = UNIT_KEY_MAP[cycle_unit]
    interval = max(1, int(cycle_interval or 1))
    count, k = 0, 1
    # 針對行：倍數迴圈上限 20000 防呆，避免異常資料無限迴圈
    while k <= 20000:
        d = base + relativedelta(**{key: interval * k})
        if d > end_date:
            break
        if d >= today:
            count += 1
        k += 1
    return count


class CashFlowEngine:
    # --- 小標題：calculate_projection ---
    # 作用：計算所選週期內啟用中週期項目累積變動，回傳顯示字串與明細
    def calculate_projection(self, current_vault, transactions, period="MONTH", today=None):
        today = date.today() if today is None else parse_date(today)
        period = period if period in PERIOD_DAYS else "MONTH"
        delta_total, details = 0.0, []
        for tx in transactions:
            if tx.get("cycle_unit") is None or int(tx.get("is_active", 1)) != 1:
                continue
            base_str = tx.get("start_date")
            if not base_str:
                continue
            count = count_occurrences(
                base_str, tx["cycle_unit"], tx.get("cycle_interval", 1), period, today
            )
            if count > 0:
                amount = float(tx.get("amount", 0))
                change = amount * count
                delta_total += change
                details.append({"tx_id": tx.get("tx_id"), "title": tx.get("title"),
                                "amount": amount, "count": count, "total_change": change})
        text = f"金庫 {_fmt_num(float(current_vault))} ({_fmt_signed(delta_total)})"
        return text, details

    # --- 小標題：get_category_totals ---
    # 作用：依所選週期累積，彙總支出／收入分類金額供圓餅圖
    def get_category_totals(self, transactions, period="MONTH", today=None):
        today = date.today() if today is None else parse_date(today)
        period = period if period in PERIOD_DAYS else "MONTH"
        expense, income, colors = {}, {}, {}
        for tx in transactions:
            cycle_unit = tx.get("cycle_unit")
            is_active = int(tx.get("is_active", 1)) == 1
            amount = float(tx.get("amount", 0))
            cat = tx.get("category_name") or "未分類"
            color = tx.get("color_hex") or "#95A5A6"
            if cycle_unit is None:
                total_val = amount  # 針對行：一般記帳已發生，全部計入
            else:
                if not is_active or not tx.get("start_date"):
                    continue
                cnt = count_occurrences(
                    tx["start_date"], cycle_unit, tx.get("cycle_interval", 1), period, today
                )
                if cnt == 0:
                    continue
                total_val = amount * cnt
            if total_val < 0:
                expense[cat] = expense.get(cat, 0.0) + abs(total_val)
                colors[cat] = color
            elif total_val > 0:
                income[cat] = income.get(cat, 0.0) + total_val
                colors[cat] = color
        return {
            "expense": [{"label": k, "amount": expense[k], "color": colors[k]} for k in expense],
            "income": [{"label": k, "amount": income[k], "color": colors[k]} for k in income],
        }