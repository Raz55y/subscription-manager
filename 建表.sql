BEGIN; -- 開啟交易保護：以下全成功才正式建表，出錯則全部還原

CREATE TABLE Users ( -- 用戶資料表
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT, -- 主鍵：用戶編號（自動遞增）
    username       TEXT NOT NULL UNIQUE,              -- 帳號：必填且不可重複
    password_hash  TEXT NOT NULL,                     -- 密碼：存 SHA-256 雜湊值（不存明碼）
    initial_vault  INTEGER NOT NULL DEFAULT 0         -- 初始本金：整數，未填預設為 0
);

CREATE TABLE Categories ( -- 消費/收入分類表
    category_id  INTEGER PRIMARY KEY AUTOINCREMENT, -- 主鍵：分類編號（自動遞增）
    user_id      INTEGER NOT NULL REFERENCES Users(user_id) ON DELETE CASCADE, -- 外鍵：所屬用戶（刪用戶時連帶刪分類）
    name         TEXT NOT NULL,                     -- 分類名稱（如：飲食、AI工具）
    color_hex    TEXT NOT NULL DEFAULT '#4A90E2',   -- 圓餅圖顯示色碼（預設藍色）
    UNIQUE (user_id, name)                          -- 複合唯一：同一用戶不可建立同名分類
);

CREATE TABLE Transactions ( -- 帳目與訂閱總表（單次與週期共用）
    tx_id             INTEGER PRIMARY KEY AUTOINCREMENT, -- 主鍵：帳目編號（自動遞增）
    user_id           INTEGER NOT NULL REFERENCES Users(user_id) ON DELETE CASCADE, -- 外鍵：所屬用戶（刪用戶時連帶刪帳目）
    category_id       INTEGER REFERENCES Categories(category_id) ON DELETE SET NULL, -- 外鍵：所屬分類（刪分類時保留帳目，此欄改為 NULL）
    title             TEXT NOT NULL,                     -- 帳目名稱
    amount            INTEGER NOT NULL,                  -- 金額（支出存負數、收入存正數）
    cycle_unit        TEXT CHECK (cycle_unit IN ('DAY','WEEK','MONTH','YEAR')), -- 週期單位（NULL 代表單次；訂閱限日/週/月/年）
    cycle_interval    INTEGER NOT NULL DEFAULT 1 CHECK (cycle_interval >= 1), -- 週期間隔（預設每 1 單位扣一次，不可小於 1）
    start_date        TEXT NOT NULL CHECK (length(start_date) = 10), -- 發生日或訂閱起始日（強制 YYYY-MM-DD 共 10 碼）
    necessity_stars   INTEGER NOT NULL DEFAULT 5 CHECK (necessity_stars BETWEEN 1 AND 5), -- 必要程度星級（預設 5 星，限制 1～5）
    is_active         INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)), -- 狀態：1=啟用中、0=已停用
    deactivated_date  TEXT CHECK (length(deactivated_date) = 10), -- 停用日期（啟用中為 NULL，停用時為 10 碼日期）
    CHECK ((is_active = 1) = (deactivated_date IS NULL)) -- 防呆約束：啟用(1)停用日必為空；停用(0)停用日必有值
);
CREATE INDEX idx_tx_user ON Transactions(user_id); -- 建立索引：加速依用戶查詢帳目

CREATE TRIGGER add_default_categories AFTER INSERT ON Users -- 觸發器：每當新增用戶後自動執行
BEGIN
    INSERT INTO Categories (user_id, name, color_hex) VALUES -- 自動為新用戶 (NEW.user_id) 寫入 8 個預設分類
    (NEW.user_id,'AI工具','#4A90E2'), (NEW.user_id,'影音娛樂','#E67E22'),
    (NEW.user_id,'飲食','#2ECC71'), (NEW.user_id,'交通','#9B59B6'),
    (NEW.user_id,'日常購物','#F1C40F'), (NEW.user_id,'學習/工作','#1ABC9C'),
    (NEW.user_id,'投資理財','#E74C3C'), (NEW.user_id,'其他','#95A5A6');
END;

INSERT INTO Users (username, password_hash, initial_vault) VALUES -- 插入預設測試帳號（密碼皆為 1234 的 SHA-256）
('user1','03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4',30000), -- 測試帳號 1，本金 30000
('user2','03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4',10000); -- 測試帳號 2，本金 10000

INSERT INTO Transactions -- 插入預設示範帳目（用 SQLite 動態日期確保展示當天能觸發紅黃警告）
(user_id, category_id, title, amount, cycle_unit, start_date, necessity_stars, is_active, deactivated_date)
VALUES
(1,1,'ChatGPT Plus',-650,'MONTH',date('now','localtime','+2 days','-1 month'),4,1,NULL), -- 2天後扣款（觸發淡紅警告）
(1,2,'YouTube Premium',-179,'MONTH',date('now','localtime','+8 days','-1 month'),5,1,NULL), -- 正常月訂閱
(1,1,'Claude Pro',-650,'MONTH',date('now','localtime','+12 days','-1 month'),2,1,NULL), -- 2星低必要（觸發淡黃警告）
(1,7,'股票賣出',5000,NULL,date('now','localtime','-1 day'),5,1,NULL), -- 昨日單次收入（cycle_unit 為 NULL）
(1,3,'買菜',-350,NULL,date('now','localtime'),5,1,NULL), -- 今日單次支出
(1,2,'舊訂閱方案',-99,'MONTH',date('now','localtime','-40 days'),3,0,date('now','localtime','-10 days')), -- 10天前停用的訂閱
(2,10,'Spotify',-149,'MONTH',date('now','localtime','+5 days','-1 month'),4,1,NULL), -- user2 的月訂閱
(2,11,'午餐',-120,NULL,date('now','localtime'),5,1,NULL); -- user2 的單次支出

COMMIT; -- 確認交易並正式寫入硬碟