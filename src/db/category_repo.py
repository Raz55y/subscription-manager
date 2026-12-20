# ==============================================================================
# 【大標題 1】分類資料存取層
# ------------------------------------------------------------------------------
# 作用：查詢、新增（防空格污染）、刪除分類。
# 邊界（允許）：Categories 表 SQL。
# 邊界（嚴禁）：不可刪除交易；FK SET NULL 讓帳目保留為未分類。
# ==============================================================================
from db import OpResult


class CategoryRepository:
    def __init__(self, conn):
        self.conn = conn

    # --- 小標題：get_user_categories ---
    # 作用：列出該使用者全部分類
    def get_user_categories(self, user_id):
        rows = self.conn.execute(
            "SELECT category_id, name, color_hex FROM Categories WHERE user_id=? ORDER BY category_id",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- 小標題：add_category ---
    # 作用：新增分類；已存在則直接回傳既有 id
    def add_category(self, user_id, name, color_hex="#4A90E2"):
        name = (name or "").strip()
        if not name:
            return OpResult(False, "分類名稱不可為空", error_code="EMPTY_NAME")
        row = self.conn.execute(
            "SELECT category_id FROM Categories WHERE user_id=? AND name=?",
            (user_id, name),
        ).fetchone()
        if row:
            return OpResult(True, "分類已存在", data=row["category_id"])
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO Categories (user_id, name, color_hex) VALUES (?, ?, ?)",
                (user_id, name, color_hex),
            )
        return OpResult(True, "新增分類成功", data=cur.lastrowid)

    # --- 小標題：delete_category ---
    # 作用：刪除分類；原帳目由 FK ON DELETE SET NULL 轉為未分類
    def delete_category(self, user_id, category_id):
        with self.conn:
            cur = self.conn.execute(
                "DELETE FROM Categories WHERE user_id=? AND category_id=?",
                (user_id, category_id),
            )
        if cur.rowcount == 0:
            return OpResult(False, "找不到分類", error_code="NOT_FOUND")
        return OpResult(True, "分類已刪除")