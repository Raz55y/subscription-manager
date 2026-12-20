# ==============================================================================
# 【大標題 1】交易與週期訂閱資料存取層
# ------------------------------------------------------------------------------
# 作用：新增（ACID 加減金庫）、刪除、停用／啟用、改星級、查詢。
# 邊界（允許）：Transactions SQL；呼叫 logic.projector 計算下次扣款日。
# 邊界（嚴禁）：不可碰 UI；不可自己重寫日期遞推邏輯。
# ==============================================================================
from datetime import date
from db import OpResult
from logic.projector import calc_next_billing_date


class TransactionRepository:
    def __init__(self, conn):
        self.conn = conn

    # --- 小標題：get_user_transactions ---
    # 作用：JOIN 分類名稱與顏色回傳該用戶帳目
    def get_user_transactions(self, user_id):
        rows = self.conn.execute(
            """
            SELECT t.tx_id, t.user_id, t.category_id, t.title, t.amount,
                   t.cycle_unit, t.cycle_interval, t.start_date, t.next_billing_date,
                   t.necessity_stars, t.is_active, t.deactivated_date,
                   COALESCE(c.name, '未分類') AS category_name,
                   COALESCE(c.color_hex, '#95A5A6') AS color_hex
            FROM Transactions t
            LEFT JOIN Categories c ON t.category_id = c.category_id
            WHERE t.user_id = ?
            ORDER BY t.tx_id DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- 小標題：add_transaction ---
    # 作用：新增一般記帳或週期訂閱（使用 **kwargs 防呆）
    def add_transaction(self, **kwargs):
        uid = kwargs.get("user_id")
        title = (kwargs.get("title") or "").strip()
        if uid is None or not title:
            return OpResult(False, "使用者或項目名稱不可為空", error_code="INVALID_INPUT")
        try:
            amount = float(kwargs.get("amount"))
            interval = max(1, int(kwargs.get("cycle_interval", 1) or 1))
            stars = max(1, min(5, int(kwargs.get("necessity_stars", 5) or 5)))
        except (TypeError, ValueError):
            return OpResult(False, "金額／週期／星級格式錯誤", error_code="TYPE_ERROR")

        category_id = kwargs.get("category_id")
        cycle_unit = kwargs.get("cycle_unit")
        start_date = kwargs.get("start_date") or date.today().strftime("%Y-%m-%d")

        if cycle_unit is None:
            next_billing = None
        else:
            try:
                next_billing = calc_next_billing_date(start_date, cycle_unit, interval).strftime("%Y-%m-%d")
            except ValueError as e:
                return OpResult(False, str(e), error_code="INVALID_CYCLE")

        try:
            # 針對行：同一交易內 INSERT 帳目；一般記帳同步 UPDATE 金庫
            with self.conn:
                cur = self.conn.execute(
                    """
                    INSERT INTO Transactions
                    (user_id, category_id, title, amount, cycle_unit, cycle_interval,
                     start_date, next_billing_date, necessity_stars, is_active, deactivated_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, NULL)
                    """,
                    (uid, category_id, title, amount, cycle_unit, interval,
                     start_date, next_billing, stars),
                )
                tx_id = cur.lastrowid
                if cycle_unit is None:
                    self.conn.execute(
                        "UPDATE Users SET initial_vault = initial_vault + ? WHERE user_id=?",
                        (amount, uid),
                    )
            return OpResult(True, "新增成功", data=tx_id)
        except Exception as e:
            return OpResult(False, f"資料庫寫入失敗：{e}", error_code="DB_ERROR")

    # --- 小標題：delete_transaction ---
    # 作用：永久刪除單筆交易（不回溯金庫）
    def delete_transaction(self, tx_id):
        with self.conn:
            cur = self.conn.execute("DELETE FROM Transactions WHERE tx_id=?", (tx_id,))
        return OpResult(cur.rowcount > 0, "已刪除" if cur.rowcount else "找不到資料")

    # --- 小標題：toggle_subscription ---
    # 作用：停用＝取消訂閱；啟用＝以今天為新起點重算扣款日
    def toggle_subscription(self, tx_id):
        row = self.conn.execute("SELECT * FROM Transactions WHERE tx_id=?", (tx_id,)).fetchone()
        if not row:
            return OpResult(False, "找不到該筆資料", error_code="NOT_FOUND")
        if row["cycle_unit"] is None:
            return OpResult(False, "一般記帳不可停用／啟用", error_code="NOT_RECURRING")
        today_str = date.today().strftime("%Y-%m-%d")
        with self.conn:
            if row["is_active"] == 1:
                self.conn.execute(
                    "UPDATE Transactions SET is_active=0, deactivated_date=? WHERE tx_id=?",
                    (today_str, tx_id),
                )
                return OpResult(True, "已停用")
            next_str = calc_next_billing_date(
                today_str, row["cycle_unit"], row["cycle_interval"]
            ).strftime("%Y-%m-%d")
            self.conn.execute(
                """UPDATE Transactions
                   SET is_active=1, deactivated_date=NULL, start_date=?, next_billing_date=?
                   WHERE tx_id=?""",
                (today_str, next_str, tx_id),
            )
            return OpResult(True, "已重新啟用")

    # --- 小標題：update_stars ---
    # 作用：修改 1~5 星並防呆
    def update_stars(self, tx_id, stars):
        try:
            stars = max(1, min(5, int(stars)))
        except (TypeError, ValueError):
            return OpResult(False, "星級必須是整數", error_code="TYPE_ERROR")
        with self.conn:
            cur = self.conn.execute(
                "UPDATE Transactions SET necessity_stars=? WHERE tx_id=?", (stars, tx_id)
            )
        return OpResult(cur.rowcount > 0, "已更新星級")