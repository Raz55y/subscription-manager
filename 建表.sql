-- ============================================================
-- 多用戶個人記帳與週期訂閱管理系統：建表.sql
-- 資料庫：SQLite3
-- ============================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

DROP TABLE IF EXISTS Transactions;
DROP TABLE IF EXISTS Categories;
DROP TABLE IF EXISTS Users;

CREATE TABLE Users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    initial_vault  REAL NOT NULL DEFAULT 0
);

CREATE TABLE Categories (
    category_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    name         TEXT NOT NULL,
    color_hex    TEXT NOT NULL DEFAULT '#4A90E2',
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    UNIQUE (user_id, name)
);

CREATE TABLE Transactions (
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

CREATE INDEX idx_active_recurring
ON Transactions(user_id, next_billing_date)
WHERE cycle_unit IS NOT NULL AND is_active = 1;

CREATE INDEX idx_tx_user ON Transactions(user_id);

INSERT INTO Users (username, password_hash, initial_vault) VALUES
('user1', '03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4', 34650),
('user2', '03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4', 9880);

INSERT INTO Categories (user_id, name, color_hex) VALUES
(1, 'AI工具', '#4A90E2'), (1, '影音娛樂', '#E67E22'), (1, '飲食', '#2ECC71'),
(1, '交通', '#9B59B6'), (1, '日常購物', '#F1C40F'), (1, '學習/工作', '#1ABC9C'),
(1, '投資理財', '#E74C3C'), (1, '其他', '#95A5A6'),
(2, 'AI工具', '#4A90E2'), (2, '影音娛樂', '#E67E22'), (2, '飲食', '#2ECC71'),
(2, '交通', '#9B59B6'), (2, '日常購物', '#F1C40F'), (2, '學習/工作', '#1ABC9C'),
(2, '投資理財', '#E74C3C'), (2, '其他', '#95A5A6');

INSERT INTO Transactions
(user_id, category_id, title, amount, cycle_unit, cycle_interval, start_date, next_billing_date, necessity_stars, is_active, deactivated_date)
VALUES
(1, 1, 'ChatGPT Plus', -650, 'MONTH', 1, date('now','localtime','+2 days','-1 month'), date('now','localtime','+2 days'), 4, 1, NULL),
(1, 2, 'YouTube Premium', -179, 'MONTH', 1, date('now','localtime','+8 days','-1 month'), date('now','localtime','+8 days'), 5, 1, NULL),
(1, 1, 'Claude Pro', -650, 'MONTH', 1, date('now','localtime','+12 days','-1 month'), date('now','localtime','+12 days'), 2, 1, NULL),
(1, 7, '股票賣出', 5000, NULL, 1, date('now','localtime','-1 day'), NULL, 5, 1, NULL),
(1, 3, '買菜', -350, NULL, 1, date('now','localtime'), NULL, 5, 1, NULL),
(1, 2, '舊訂閱方案', -99, 'MONTH', 1, date('now','localtime','-40 days'), date('now','localtime','-10 days'), 3, 0, date('now','localtime','-10 days'));

INSERT INTO Transactions
(user_id, category_id, title, amount, cycle_unit, cycle_interval, start_date, next_billing_date, necessity_stars, is_active, deactivated_date)
VALUES
(2, 10, 'Spotify', -149, 'MONTH', 1, date('now','localtime','+5 days','-1 month'), date('now','localtime','+5 days'), 4, 1, NULL),
(2, 11, '午餐', -120, NULL, 1, date('now','localtime'), NULL, 5, 1, NULL);
