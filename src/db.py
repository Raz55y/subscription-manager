import hashlib  # 內建加密模組（用來做 SHA-256 密碼雜湊）
import os       # 內建作業系統模組（用來組合跨平台檔案路徑）
import sqlite3  # 內建 SQLite 資料庫驅動模組
import sys      # 內建系統模組（用來判斷是否被打包成 .exe 執行檔）
from datetime import date  # 匯入日期工具

# 預設 16 組分類色票，新增分類時會依序循環指派
CATEGORY_COLORS = [
    "#4A90E2", "#E67E22", "#2ECC71", "#9B59B6",
    "#F1C40F", "#1ABC9C", "#E74C3C", "#95A5A6",
    "#3498DB", "#D35400", "#27AE60", "#8E44AD",
    "#F39C12", "#16A085", "#C0392B", "#7F8C8D",
]


# 取得專案根目錄路徑（相容一般開發執行與打包後的執行檔）
def project_root():
    if getattr(sys, "frozen", False):             # 若已打包成 .exe，frozen 屬性會是 True
        return os.path.dirname(sys.executable)    # 回傳 .exe 所在的資料夾
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 一般模式時往上找兩層目錄


# 取得 建表.sql 的完整檔案路徑
def schema_path():
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "建表.sql")  # 打包模式：從暫存解壓目錄找
    return os.path.join(project_root(), "建表.sql")    # 一般模式：從專案根目錄找


# 取得預設資料庫檔案 family_vault.db 的完整路徑
def default_db_path():
    return os.path.join(project_root(), "family_vault.db")


# 開啟資料庫連線；若資料表尚未建立，則自動讀取 建表.sql 初始化
def connect(path=None):
    conn = sqlite3.connect(path or default_db_path())  # 沒傳路徑就連硬碟檔案（測試時會傳 :memory:）
    conn.row_factory = sqlite3.Row                     # 讓查詢結果可以用欄位名稱取值（如 row["username"]）
    conn.execute("PRAGMA foreign_keys = ON")           # 強制開啟外鍵約束（SQLite 預設是關閉的）
    conn.execute("PRAGMA journal_mode = WAL")          # 開啟 WAL 日誌模式，提升讀寫效能並避免鎖死
    has_users = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Users'"  # 檢查系統目錄是否已有 Users 表
    ).fetchone()
    if not has_users:                                  # 找不到代表是全新空資料庫
        with open(schema_path(), "r", encoding="utf-8") as f:
            conn.executescript(f.read())               # 一次執行整份 建表.sql 建立表格與預設資料
    return conn                                        # 回傳連線物件供主程式使用


# 將明碼轉成 UTF-8 位元組後，用 SHA-256 壓成 64 碼 16 進位字串
def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# 註冊新帳號：驗證欄位並寫入 Users 表，回傳 (新用戶ID, 錯誤訊息)
def register(conn, username, password, initial_vault=0):
    name = (username or "").strip()            # 去除前後空白字元
    if not name:
        return None, "帳號不可為空"
    if not password:
        return None, "密碼不可為空"
    try:
        initial = int(initial_vault)           # 嘗試把初始本金轉成整數
    except (TypeError, ValueError):
        return None, "初始本金必須是整數"
    if initial < 0:
        return None, "初始本金不可為負"
    try:
        with conn:                             # 開啟交易：成功自動存檔 (Commit)，失敗自動還原 (Rollback)
            cur = conn.execute(
                "INSERT INTO Users (username, password_hash, initial_vault) VALUES (?, ?, ?)",  # 用 ? 佔位符防 SQL 注入
                (name, hash_password(password), initial),
            )
        return cur.lastrowid, None             # 註冊成功（同時會觸發 SQL 裡的 TRIGGER 自動建 8 個分類）
    except sqlite3.IntegrityError:             # 撞到 username UNIQUE 限制時會丟出此錯誤
        return None, "帳號已存在"


# 驗證登入：比對帳號與密碼雜湊，成功回傳用戶字典，失敗回傳 None
def login(conn, username, password):
    name = (username or "").strip()
    if not name or not password:
        return None
    row = conn.execute(
        "SELECT user_id, username, initial_vault FROM Users WHERE username = ? AND password_hash = ?",
        (name, hash_password(password)),
    ).fetchone()
    return dict(row) if row else None          # 將 sqlite3.Row 轉成標準 Python 字典


# 計算帳面餘額：初始本金 + 所有單次記帳 (cycle_unit IS NULL) 的總和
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
        """,  # LEFT JOIN 確保沒帳目時仍能查到本金；COALESCE 把空值 SUM 轉成 0
        (user_id,),
    ).fetchone()
    return int(row["balance"]) if row else 0


# 列出指定用戶的所有分類（依建立順序排列）
def list_categories(conn, user_id):
    rows = conn.execute(
        "SELECT category_id, name, color_hex FROM Categories WHERE user_id = ? ORDER BY category_id",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


# 新增分類（若同名分類已存在，則直接回傳現有的 category_id）
def add_category(conn, user_id, name, color_hex=None):
    clean = (name or "").strip()
    if not clean:
        return None, "分類名稱不可為空"
    row = conn.execute(
        "SELECT category_id FROM Categories WHERE user_id = ? AND name = ?",
        (user_id, clean),
    ).fetchone()
    if row:
        return row["category_id"], None        # 已存在就直接沿用舊 ID
    if color_hex is None:
        count = conn.execute(
            "SELECT COUNT(*) FROM Categories WHERE user_id = ?", (user_id,)
        ).fetchone()[0]                        # 計算該用戶目前有幾個分類
        color_hex = CATEGORY_COLORS[count % len(CATEGORY_COLORS)]  # 依數量取餘數，輪流分配色碼
    with conn:
        cur = conn.execute(
            "INSERT INTO Categories (user_id, name, color_hex) VALUES (?, ?, ?)",
            (user_id, clean, color_hex),
        )
    return cur.lastrowid, None


# 刪除指定分類（資料庫外鍵會自動把相關帳目的 category_id 設為 NULL）
def delete_category(conn, user_id, category_id):
    with conn:
        cur = conn.execute(
            "DELETE FROM Categories WHERE user_id = ? AND category_id = ?",
            (user_id, category_id),
        )
    return cur.rowcount > 0                    # 回傳是否確實刪除到資料


# 查詢指定用戶的所有帳目，並 LEFT JOIN 分類表取得分類名稱與色碼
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
        """,  # 若分類已刪除 (c.name 為 NULL)，COALESCE 會自動補上「未分類」與預設灰色
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


# 新增一筆單次帳目或週期訂閱，預設為啟用狀態 (is_active=1)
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
        start_date = date.today().isoformat()  # 未傳日期時預設為今天 (YYYY-MM-DD)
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


# 依帳目編號永久刪除該筆紀錄
def delete_transaction(conn, tx_id):
    with conn:
        cur = conn.execute("DELETE FROM Transactions WHERE tx_id = ?", (tx_id,))
    return cur.rowcount > 0


# 切換訂閱的啟用/停用狀態（單次帳目不可操作）
def toggle_subscription(conn, tx_id, today_str):
    row = conn.execute(
        "SELECT cycle_unit, is_active FROM Transactions WHERE tx_id = ?",
        (tx_id,),
    ).fetchone()
    if not row:
        return False, "找不到資料"
    if row["cycle_unit"] is None:              # 單次記帳沒有週期，直接擋掉
        return False, "單次記帳不可停用或啟用"
    with conn:
        if row["is_active"] == 1:              # 原本啟用中 -> 改為停用 (0)，並記錄停用日期
            conn.execute(
                "UPDATE Transactions SET is_active = 0, deactivated_date = ? WHERE tx_id = ?",
                (today_str, tx_id),
            )
        else:                                  # 原本已停用 -> 重新啟用 (1)，清空停用日，並把起始日重設為今天
            conn.execute(
                """
                UPDATE Transactions
                SET is_active = 1, deactivated_date = NULL, start_date = ?
                WHERE tx_id = ?
                """,
                (today_str, tx_id),
            )
    return True, None


# 更新指定帳目的必要程度星級 (1～5)
def update_stars(conn, tx_id, stars):
    with conn:
        cur = conn.execute(
            "UPDATE Transactions SET necessity_stars = ? WHERE tx_id = ?",
            (int(stars), tx_id),
        )
    return cur.rowcount > 0