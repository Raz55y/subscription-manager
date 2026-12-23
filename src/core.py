import re  # 正規表達式模組（用來檢查金額字串是否為純數字）
from datetime import date, datetime  # 日期與日期時間處理工具
from itertools import takewhile      # 迭代器工具：符合條件時持續取值，不符即停止，用來截取「截止日前的所有扣款日」
from dateutil.relativedelta import relativedelta  # 智慧日期加減（自動處理大小月與閏年 2/29）


CYCLE_UNITS = ("DAY", "WEEK", "MONTH", "YEAR")  # 合法的四種訂閱週期單位
CYCLE_ORDER = {None: 0, "DAY": 1, "WEEK": 2, "MONTH": 3, "YEAR": 4}  # 週期排序對照表（轉成數字比大小）


# 統一將字串或 datetime 物件轉成標準 date 物件（YYYY-MM-DD）
def as_date(value):
    if isinstance(value, datetime):  # 必須先判斷 datetime（因 datetime 是 date 的子類別）
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()  # 解析 YYYY-MM-DD 格式字串
    raise ValueError("日期格式錯誤")


# 日期位移：依單位（DAY/WEEK/MONTH/YEAR）與數量加減日期
def shift(day, unit, count):
    return day + relativedelta(**{unit.lower() + "s": count})  # 動態展開成如 months=1 的參數


# 檢查輸入金額並依「支出/收入」轉成負數或正整數
def normalize_amount(kind, raw):
    if kind not in ("EXPENSE", "INCOME"):
        raise ValueError("類型必須是支出或收入")
    if isinstance(raw, bool):  # 擋掉布林值（Python 中 True 等同整數 1）
        raise ValueError("金額必須是大於 0 的整數")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if not text or not re.fullmatch(r"\d+", text):  # 只允許純數字字元（擋掉小數點與負號）
            raise ValueError("金額必須是大於 0 的整數")
        value = int(text)
    else:
        raise ValueError("金額必須是大於 0 的整數")
    if value <= 0:
        raise ValueError("金額必須是大於 0 的整數")
    return -value if kind == "EXPENSE" else value  # 支出回傳負數、收入回傳正數


# 日期產生器（Generator）：從起始日開始，隨叫隨算往後推算每次扣款日
def billing_dates(start, unit, interval, today):
    start = as_date(start)
    today = as_date(today)
    n = 0 if start > today else 1  # 若起始日在未來，第 0 期就是起始日；否則從第 1 期起算
    while True:
        yield shift(start, unit, n * interval)  # 每次呼叫 next() 才算出下一個扣款日
        n += 1


# 推算「下一次扣款日」字串（抓出第一個大於或等於今天的扣款日）
def calc_next_billing_date(start_date, cycle_unit, cycle_interval, today):
    today = as_date(today)
    dates = billing_dates(start_date, cycle_unit, cycle_interval, today)
    return next(d for d in dates if d >= today).isoformat()


# 計算單筆帳目在指定統計區間（日/週/月/年）內要計入的金額
def window_amount(tx, period, today):
    today = as_date(today)
    if tx["cycle_unit"] is None:  # 情況 A：單次記帳 -> 統計「過去」區間內已發生的金額
        day = as_date(tx["start_date"])
        inside = day == today if period == "DAY" else shift(today, period, -1) < day <= today
        return tx["amount"] if inside else 0
    if not tx["is_active"]:       # 情況 B：已停用的訂閱 -> 不計入任何預估金額
        return 0
    if period == "DAY":           # 情況 C：啟用中訂閱選「日」區間 -> 看下次扣款日是否就在今天
        due = calc_next_billing_date(
            tx["start_date"], tx["cycle_unit"], tx["cycle_interval"], today
        )
        return tx["amount"] if due == today.isoformat() else 0
    # 情況 D：啟用中訂閱選「週/月/年」 -> 計算未來這段時間內總共會扣款幾次
    end = shift(today, period, 1)  # 統計區間的未來終點日
    dates = billing_dates(tx["start_date"], tx["cycle_unit"], tx["cycle_interval"], today)
    return tx["amount"] * sum(d > today for d in takewhile(lambda d: d <= end, dates))


# 加總區間內所有「單次記帳」的淨額
def sum_net_single(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx["cycle_unit"] is None:
            total += window_amount(tx, period, today)
    return total


# 加總區間內所有「支出型訂閱（amount < 0）」的預估總額
def sum_net_subscription(transactions, period, today):
    total = 0
    for tx in transactions:
        if tx["cycle_unit"] is None or tx["amount"] >= 0:
            continue
        total += window_amount(tx, period, today)
    return total


# 依分類名稱彙整支出與收入總額，整理成圓餅圖需要的資料格式
def category_totals(transactions, period, today):
    expense = {}  # 存放各分類支出總額（轉正數）
    income = {}   # 存放各分類收入總額
    colors = {}   # 存放各分類對應的色碼

    for tx in transactions:
        amount = window_amount(tx, period, today)
        if amount == 0:  # 本區間無金額則略過
            continue
        category = tx["category_name"]
        colors[category] = tx["color_hex"]
        if amount < 0:
            expense[category] = expense.get(category, 0) + abs(amount)  # 取絕對值供圓餅圖計算比例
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


# 資料加工廠：為每筆帳目計算下次扣款日、閒置天數、緊急警告（淡紅）與浪費警告（淡黃）
def analyze_alerts(transactions, today):
    current = as_date(today)
    result = []

    for tx in transactions:
        item = dict(tx)  # 複製一份字典，避免直接改動原始資料
        cycle_unit = item.get("cycle_unit")
        is_active = int(item.get("is_active", 0)) == 1
        amount = int(item.get("amount", 0))
        stars = int(item.get("necessity_stars", 5))

        next_billing = None
        is_urgent = False   # 緊急扣款旗標（距扣款 <= 3 天）
        is_leakage = False  # 訂閱浪費旗標（星級 <= 2 顆星）
        inactive_days = None

        if cycle_unit is not None and is_active:  # 啟用中的週期項目才算下次扣款日
            next_billing = calc_next_billing_date(
                item["start_date"],
                cycle_unit,
                item.get("cycle_interval", 1),
                current,
            )
            if amount < 0:  # 支出型訂閱才做扣款逼近與低星級檢查
                days_left = (as_date(next_billing) - current).days
                if days_left <= 3:
                    is_urgent = True
                if stars <= 2:
                    is_leakage = True

        if not is_active and item.get("deactivated_date"):  # 已停用則計算閒置天數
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
        item["row_tag"] = "urgent" if is_urgent else ("leakage" if is_leakage else "")  # 紅底優先於黃底

        result.append(item)

    return result


# 內部輔助函式：取得指定欄位的排序比較值
def _sort_value(row, sort_key):
    if sort_key == "stars":
        return row["necessity_stars"]
    if sort_key == "title":
        return row["title"].lower()  # 轉小寫再比，避免英文大小寫影響順序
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


# 表格排序：確保空白值（如單次帳目的下次扣款日）無論升冪或降冪永遠排在最後面
def sort_rows(rows, sort_key, descending=False):
    filled = []  # 有值的列
    empty = []   # 空值的列
    for row in rows:
        value = _sort_value(row, sort_key)
        if value is None or value == "":
            empty.append(row)
        else:
            filled.append((value, row))
    filled.sort(key=lambda pair: pair[0], reverse=descending)  # 只對有值的資料排序
    return [row for _, row in filled] + empty  # 空值永遠接在尾巴