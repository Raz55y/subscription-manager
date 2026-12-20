# ==============================================================================
# 【大標題 1】使用者資料存取層
# ------------------------------------------------------------------------------
# 作用：註冊、登入驗證、查詢金庫。
# 邊界（允許）：Users 表 SQL 與密碼雜湊。
# 邊界（嚴禁）：不可碰 UI、不可算推演。
# ==============================================================================
import hashlib
from datetime import date
from db import AuthResult, OpResult


class UserRepository:
    def __init__(self, conn):
        self.conn = conn

    @staticmethod
    def _hash_password(password):
        # 針對行：SHA-256 單向雜湊，不存明碼
        return hashlib.sha256(str(password).encode("utf-8")).hexdigest()

    # --- 小標題：register_user ---
    # 作用：建立新帳號，回傳標準化 AuthResult
    def register_user(self, username, password, initial_vault=0.0):
        username = (username or "").strip()
        if not username:
            return AuthResult(False, "帳號不可為空", error_code="EMPTY_USERNAME")
        if not password:
            return AuthResult(False, "密碼不可為空", error_code="EMPTY_PASSWORD")
        try:
            initial_vault = float(initial_vault)
        except (TypeError, ValueError):
            return AuthResult(False, "初始金庫必須是數字", error_code="INVALID_VAULT")
        pwd_hash = self._hash_password(password)
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO Users (username, password_hash, initial_vault) VALUES (?, ?, ?)",
                    (username, pwd_hash, initial_vault),
                )
                uid = cur.lastrowid
            return AuthResult(True, "註冊成功", user_id=uid, username=username,
                              initial_vault=initial_vault)
        except Exception:
            # 針對行：UNIQUE 衝突等一律回傳結構化錯誤
            return AuthResult(False, "此帳號已存在", error_code="DUPLICATE_USER")

    # --- 小標題：login_user ---
    # 作用：驗證帳密，成功回傳使用者資料
    def login_user(self, username, password):
        username = (username or "").strip()
        if not username or not password:
            return AuthResult(False, "請輸入帳號與密碼", error_code="EMPTY_INPUT")
        pwd_hash = self._hash_password(password)
        row = self.conn.execute(
            "SELECT user_id, username, initial_vault FROM Users WHERE username=? AND password_hash=?",
            (username, pwd_hash),
        ).fetchone()
        if not row:
            return AuthResult(False, "帳號或密碼錯誤", error_code="AUTH_FAILED")
        return AuthResult(True, "登入成功", user_id=row["user_id"],
                          username=row["username"], initial_vault=float(row["initial_vault"]))

    # --- 小標題：get_user_vault ---
    # 作用：查詢目前實際金庫餘額
    def get_user_vault(self, user_id):
        row = self.conn.execute(
            "SELECT initial_vault FROM Users WHERE user_id=?", (user_id,)
        ).fetchone()
        return float(row["initial_vault"]) if row else 0.0

    # --- 小標題：adjust_vault ---
    # 作用：一般記帳同步加減金庫（供 transaction_repo 交易內呼叫）
    def adjust_vault(self, user_id, delta):
        with self.conn:
            self.conn.execute(
                "UPDATE Users SET initial_vault = initial_vault + ? WHERE user_id=?",
                (float(delta), user_id),
            )