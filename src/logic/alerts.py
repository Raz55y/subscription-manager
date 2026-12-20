# ==============================================================================
# 【大標題 1】警示與狀態判定層
# ------------------------------------------------------------------------------
# 作用：附加自動滾動後扣款日、紅底（≤3天）、黃底（≤2星）、停用閒置天數。
# 邊界（允許）：純記憶體計算，接受交易清單。
# 邊界（嚴禁）：不可 import sqlite3；不可改資料庫。
# ==============================================================================
from datetime import date
from logic.projector import calc_next_billing_date, parse_date


# --- 小標題：analyze_alerts ---
# 作用：回傳附加警示欄位的交易清單
def analyze_alerts(transactions, today=None):
    today = date.today() if today is None else parse_date(today)
    result = []
    for tx in transactions:
        item = dict(tx)
        is_recurring = item.get("cycle_unit") is not None
        is_active = int(item.get("is_active", 1)) == 1
        amount = float(item.get("amount", 0))

        is_urgent, is_leakage, inactive_days, display_next = False, False, None, None

        # 針對行：啟用中的週期項目，自動滾到未來最近扣款日
        if is_recurring and is_active and item.get("start_date"):
            nxt = calc_next_billing_date(
                item["start_date"], item["cycle_unit"], item.get("cycle_interval", 1), today
            )
            display_next = nxt.strftime("%Y-%m-%d")
            # 針對行：只有支出快扣款才標紅，收入不標紅
            if amount < 0 and (nxt - today).days <= 3:
                is_urgent = True

        # 針對行：支出型週期且星級 <= 2 標黃（漏水訂閱）
        if is_recurring and is_active and amount < 0:
            if int(item.get("necessity_stars", 5) or 5) <= 2:
                is_leakage = True

        # 針對行：停用項目算閒置天數
        if not is_active and item.get("deactivated_date"):
            deact = parse_date(item["deactivated_date"])
            inactive_days = max(0, (today - deact).days)

        item["is_urgent"] = is_urgent
        item["is_leakage"] = is_leakage
        item["inactive_days"] = inactive_days
        item["display_next_billing"] = display_next
        result.append(item)
    return result