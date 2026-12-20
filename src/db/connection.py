# ==============================================================================
# 【大標題 1】資料庫連線與建表層
# ------------------------------------------------------------------------------
# 作用：解析 DB 路徑（相容 PyInstaller）、開啟 WAL 與外來鍵、建立三張表與索引。
# 邊界（允許）：SQLite 連線、PRAGMA、DDL、關閉連線。
# 邊界（嚴禁）：不可 import tkinter/matplotlib；不可做推演計算。
# ==============================================================================
import os
import sys
import sqlite3


class DatabaseManager:
    # --- 小標題：__init__ ---
    # 作用：建立連線並初始化資料表
    def __init__(self, db_name="family_vault.db"):
        # 針對行：路徑防呆後開啟連線，row_factory 讓查詢可轉 dict
        self.db_path = self._get_db_path(db_name)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        # 針對行：SQLite 預設關閉外鍵，必須每次連線手動開啟
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.execute("PRAGMA journal_mode = WAL;")
        self._init_tables()

    # --- 小標題：_get_db_path ---
    # 作用：確保打包成 .exe 後 DB 建在 .exe 同層；開發時建在專案根目錄
    def _get_db_path(self, db_name):
        if os.path.isabs(db_name):
            return db_name
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(sys.executable)
        else:
            # 針對行：connection.py 位於 src/db/，往上兩層才是專案根目錄
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        return os.path.join(base_dir, db_name)

    # --- 小標題：_init_tables ---
    # 作用：建立 Users / Categories / Transactions 與索引（可重複執行）
    def _init_tables(self):
        sql = """
        CREATE TABLE IF NOT EXISTS Users (
            user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            username       TEXT NOT NULL UNIQUE,
            password_hash  TEXT NOT NULL,
            initial_vault  REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS Categories (
            category_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            name         TEXT NOT NULL,
            color_hex    TEXT NOT NULL DEFAULT '#4A90E2',
            FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
            UNIQUE (user_id, name)
        );

        CREATE TABLE IF NOT EXISTS Transactions (
            tx_id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id            INTEGER NOT NULL,
            category_id        INTEGER,
            title              TEXT NOT NULL,
            amount             REAL NOT NULL,
            cycle_unit         TEXT CHECK (
                                   cycle_unit IS NULL OR cycle_unit IN ('DAY','WEEK','MONTH','YEAR')
                               ),
            cycle_interval     INTEGER NOT NULL DEFAULT 1 CHECK (cycle_interval >= 1),
            start_date         TEXT NOT NULL CHECK (length(start_date) = 10),
            next_billing_date  TEXT CHECK (
                                   next_billing_date IS NULL OR length(next_billing_date) = 10
                               ),
            necessity_stars    INTEGER NOT NULL DEFAULT 5 CHECK (necessity_stars BETWEEN 1 AND 5),
            is_active          INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
            deactivated_date   TEXT CHECK (
                                   deactivated_date IS NULL OR length(deactivated_date) = 10
                               ),
            FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES Categories(category_id) ON DELETE SET NULL,
            CHECK (
                (cycle_unit IS NULL AND next_billing_date IS NULL)
                OR
                (cycle_unit IS NOT NULL AND next_billing_date IS NOT NULL)
            ),
            CHECK (
                (is_active = 1 AND deactivated_date IS NULL)
                OR
                (is_active = 0 AND deactivated_date IS NOT NULL)
            )
        );

        CREATE INDEX IF NOT EXISTS idx_active_recurring
        ON Transactions(user_id, next_billing_date)
        WHERE cycle_unit IS NOT NULL AND is_active = 1;

        CREATE INDEX IF NOT EXISTS idx_tx_user ON Transactions(user_id);
        """
        # 針對行：executescript 一次執行多句 DDL，最後 commit
        self.conn.executescript(sql)
        self.conn.commit()

    # --- 小標題：close ---
    # 作用：程式關閉時安全釋放連線
    def close(self):
        self.conn.close()