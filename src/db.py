import hashlib
import os
import sqlite3
import sys
from datetime import date

CATEGORY_COLORS = [
    "#4A90E2", "#E67E22", "#2ECC71", "#9B59B6",
    "#F1C40F", "#1ABC9C", "#E74C3C", "#95A5A6",
    "#3498DB", "#D35400", "#27AE60", "#8E44AD",
    "#F39C12", "#16A085", "#C0392B", "#7F8C8D",
]

def project_root():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def schema_path():
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "建表.sql")
    return os.path.join(project_root(), "建表.sql")


def default_db_path():
    return os.path.join(project_root(), "family_vault.db")


def connect(path=None):
    conn = sqlite3.connect(path or default_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    has_users = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Users'"
    ).fetchone()
    if not has_users:
        with open(schema_path(), "r", encoding="utf-8") as f:
            conn.executescript(f.read())
    return conn


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def register(conn, username, password, initial_vault=0):
    name = (username or "").strip()
    if not name:
        return None, "帳號不可為空"
    if not password:
        return None, "密碼不可為空"
    try:
        initial = int(initial_vault)
    except (TypeError, ValueError):
        return None, "初始本金必須是整數"
    if initial < 0:
        return None, "初始本金不可為負"
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO Users (username, password_hash, initial_vault) VALUES (?, ?, ?)",
                (name, hash_password(password), initial),
            )
        return cur.lastrowid, None
    except sqlite3.IntegrityError:
        return None, "帳號已存在"


def login(conn, username, password):
    name = (username or "").strip()
    if not name or not password:
        return None
    row = conn.execute(
        "SELECT user_id, username, initial_vault FROM Users WHERE username = ? AND password_hash = ?",
        (name, hash_password(password)),
    ).fetchone()
    return dict(row) if row else None


def get_balance(conn, user_id):
    row = conn.execute(
        """
        SELECT u.initial_vault + COALESCE(SUM(
            CASE WHEN t.cycle_unit IS NULL THEN t.amount ELSE 0 END
        ), 0) AS balance
        FROM Users u
        LEFT JOIN Transactions t ON t.user_id = u.user_id
        WHERE u.user_id = ?
        GROUP BY u.user_id
        """,
        (user_id,),
    ).fetchone()
    return int(row["balance"]) if row else 0


def list_categories(conn, user_id):
    rows = conn.execute(
        "SELECT category_id, name, color_hex FROM Categories WHERE user_id = ? ORDER BY category_id",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def add_category(conn, user_id, name, color_hex=None):
    clean = (name or "").strip()
    if not clean:
        return None, "分類名稱不可為空"
    row = conn.execute(
        "SELECT category_id FROM Categories WHERE user_id = ? AND name = ?",
        (user_id, clean),
    ).fetchone()
    if row:
        return row["category_id"], None
    if color_hex is None:
        count = conn.execute(
            "SELECT COUNT(*) FROM Categories WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
        color_hex = CATEGORY_COLORS[count % len(CATEGORY_COLORS)]
    with conn:
        cur = conn.execute(
            "INSERT INTO Categories (user_id, name, color_hex) VALUES (?, ?, ?)",
            (user_id, clean, color_hex),
        )
    return cur.lastrowid, None


def delete_category(conn, user_id, category_id):
    with conn:
        cur = conn.execute(
            "DELETE FROM Categories WHERE user_id = ? AND category_id = ?",
            (user_id, category_id),
        )
    return cur.rowcount > 0


def list_transactions(conn, user_id):
    rows = conn.execute(
        """
        SELECT t.tx_id, t.user_id, t.category_id, t.title, t.amount,
               t.cycle_unit, t.cycle_interval, t.start_date,
               t.necessity_stars, t.is_active, t.deactivated_date,
               COALESCE(c.name, '未分類') AS category_name,
               COALESCE(c.color_hex, '#95A5A6') AS color_hex
        FROM Transactions t
        LEFT JOIN Categories c ON c.category_id = t.category_id
        WHERE t.user_id = ?
        ORDER BY t.tx_id DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def add_transaction(
    conn,
    user_id,
    title,
    amount,
    category_id,
    cycle_unit=None,
    cycle_interval=1,
    start_date=None,
    necessity_stars=5,
):
    if start_date is None:
        start_date = date.today().isoformat()
    with conn:
        cur = conn.execute(
            """
            INSERT INTO Transactions
            (user_id, category_id, title, amount, cycle_unit, cycle_interval,
             start_date, necessity_stars, is_active, deactivated_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, NULL)
            """,
            (
                user_id,
                category_id,
                title,
                int(amount),
                cycle_unit,
                int(cycle_interval),
                start_date,
                int(necessity_stars),
            ),
        )
    return cur.lastrowid


def delete_transaction(conn, tx_id):
    with conn:
        cur = conn.execute("DELETE FROM Transactions WHERE tx_id = ?", (tx_id,))
    return cur.rowcount > 0


def toggle_subscription(conn, tx_id, today_str):
    row = conn.execute(
        "SELECT cycle_unit, is_active FROM Transactions WHERE tx_id = ?",
        (tx_id,),
    ).fetchone()
    if not row:
        return False, "找不到資料"
    if row["cycle_unit"] is None:
        return False, "單次記帳不可停用或啟用"
    with conn:
        if row["is_active"] == 1:
            conn.execute(
                "UPDATE Transactions SET is_active = 0, deactivated_date = ? WHERE tx_id = ?",
                (today_str, tx_id),
            )
        else:
            conn.execute(
                """
                UPDATE Transactions
                SET is_active = 1, deactivated_date = NULL, start_date = ?
                WHERE tx_id = ?
                """,
                (today_str, tx_id),
            )
    return True, None


def update_stars(conn, tx_id, stars):
    with conn:
        cur = conn.execute(
            "UPDATE Transactions SET necessity_stars = ? WHERE tx_id = ?",
            (int(stars), tx_id),
        )
    return cur.rowcount > 0