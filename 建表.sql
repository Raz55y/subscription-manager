BEGIN;

CREATE TABLE Users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    initial_vault  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE Categories (
    category_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES Users(user_id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    color_hex    TEXT NOT NULL DEFAULT '#4A90E2',
    UNIQUE (user_id, name)
);
CREATE TABLE Transactions (
    tx_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER NOT NULL REFERENCES Users(user_id) ON DELETE CASCADE,
    category_id       INTEGER REFERENCES Categories(category_id) ON DELETE SET NULL,
    title             TEXT NOT NULL,
    amount            INTEGER NOT NULL,
    cycle_unit        TEXT CHECK (cycle_unit IN ('DAY','WEEK','MONTH','YEAR')),
    cycle_interval    INTEGER NOT NULL DEFAULT 1 CHECK (cycle_interval >= 1),
    start_date        TEXT NOT NULL CHECK (length(start_date) = 10),
    necessity_stars   INTEGER NOT NULL DEFAULT 5 CHECK (necessity_stars BETWEEN 1 AND 5),
    is_active         INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    deactivated_date  TEXT CHECK (length(deactivated_date) = 10),
    CHECK ((is_active = 1) = (deactivated_date IS NULL))
);
CREATE INDEX idx_tx_user ON Transactions(user_id);

CREATE TRIGGER add_default_categories AFTER INSERT ON Users
BEGIN
    INSERT INTO Categories (user_id, name, color_hex) VALUES
    (NEW.user_id,'AI工具','#4A90E2'), (NEW.user_id,'影音娛樂','#E67E22'),
    (NEW.user_id,'飲食','#2ECC71'), (NEW.user_id,'交通','#9B59B6'),
    (NEW.user_id,'日常購物','#F1C40F'), (NEW.user_id,'學習/工作','#1ABC9C'),
    (NEW.user_id,'投資理財','#E74C3C'), (NEW.user_id,'其他','#95A5A6');
END;

INSERT INTO Users (username, password_hash, initial_vault) VALUES
('user1','03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4',30000),
('user2','03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4',10000);

INSERT INTO Transactions
(user_id, category_id, title, amount, cycle_unit, start_date, necessity_stars, is_active, deactivated_date)
VALUES
(1,1,'ChatGPT Plus',-650,'MONTH',date('now','localtime','+2 days','-1 month'),4,1,NULL),
(1,2,'YouTube Premium',-179,'MONTH',date('now','localtime','+8 days','-1 month'),5,1,NULL),
(1,1,'Claude Pro',-650,'MONTH',date('now','localtime','+12 days','-1 month'),2,1,NULL),
(1,7,'股票賣出',5000,NULL,date('now','localtime','-1 day'),5,1,NULL),
(1,3,'買菜',-350,NULL,date('now','localtime'),5,1,NULL),
(1,2,'舊訂閱方案',-99,'MONTH',date('now','localtime','-40 days'),3,0,date('now','localtime','-10 days')),
(2,10,'Spotify',-149,'MONTH',date('now','localtime','+5 days','-1 month'),4,1,NULL),
(2,11,'午餐',-120,NULL,date('now','localtime'),5,1,NULL);

COMMIT;