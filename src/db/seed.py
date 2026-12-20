# ==============================================================================
# 【大標題 1】示範資料種子層（獨立抽離，避免干擾核心閱讀）
# ------------------------------------------------------------------------------
# 作用：資料庫為空時建立 user1/user2、預設 8 分類與動態日期示範資料。
# 邊界（允許）：呼叫 user_repo / cat_repo / tx_repo 建立資料。
# 邊界（嚴禁）：不可在已有資料時重複塞入。
# ==============================================================================
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta

DEFAULT_CATEGORIES = [
    ("AI工具", "#4A90E2"), ("影音娛樂", "#E67E22"), ("飲食", "#2ECC71"),
    ("交通", "#9B59B6"), ("日常購物", "#F1C40F"), ("學習/工作", "#1ABC9C"),
    ("投資理財", "#E74C3C"), ("其他", "#95A5A6"),
]


def seed_demo_data(conn, user_repo, cat_repo, tx_repo):
    # 針對行：已有使用者就不重複種子
    if conn.execute("SELECT COUNT(*) FROM Users").fetchone()[0] > 0:
        return

    today = date.today()
    d = lambda offset: (today + timedelta(days=offset)).strftime("%Y-%m-%d")
    minus_month = lambda dt, m=1: (dt - relativedelta(months=m)).strftime("%Y-%m-%d")

    u1 = user_repo.register_user("user1", "1234", 30000).user_id
    u2 = user_repo.register_user("user2", "1234", 10000).user_id

    def init_cats(uid):
        mapping = {}
        for name, color in DEFAULT_CATEGORIES:
            res = cat_repo.add_category(uid, name, color)
            mapping[name] = res.data
        return mapping

    c1, c2 = init_cats(u1), init_cats(u2)

    # --- user1 週期訂閱：2 天後紅底、8 天後正常、12 天後且 2 星黃底 ---
    n1, n2, n3 = today + timedelta(days=2), today + timedelta(days=8), today + timedelta(days=12)
    tx_repo.add_transaction(user_id=u1, category_id=c1["AI工具"], title="ChatGPT Plus",
                            amount=-650, cycle_unit="MONTH", start_date=minus_month(n1),
                            necessity_stars=4)
    tx_repo.add_transaction(user_id=u1, category_id=c1["影音娛樂"], title="YouTube Premium",
                            amount=-179, cycle_unit="MONTH", start_date=minus_month(n2),
                            necessity_stars=5)
    tx_repo.add_transaction(user_id=u1, category_id=c1["AI工具"], title="Claude Pro",
                            amount=-650, cycle_unit="MONTH", start_date=minus_month(n3),
                            necessity_stars=2)

    # --- user1 一般記帳：同步加減金庫（30000 + 5000 - 350 = 34650） ---
    tx_repo.add_transaction(user_id=u1, category_id=c1["投資理財"], title="股票賣出",
                            amount=5000, cycle_unit=None, start_date=d(-1))
    tx_repo.add_transaction(user_id=u1, category_id=c1["飲食"], title="買菜",
                            amount=-350, cycle_unit=None, start_date=d(0))

    # --- user1 已停用範例（閒置 10 天） ---
    with conn:
        conn.execute(
            """
            INSERT INTO Transactions
            (user_id, category_id, title, amount, cycle_unit, cycle_interval,
             start_date, next_billing_date, necessity_stars, is_active, deactivated_date)
            VALUES (?, ?, ?, ?, 'MONTH', 1, ?, ?, 3, 0, ?)
            """,
            (u1, c1["影音娛樂"], "舊訂閱方案", -99, d(-40), d(-10), d(-10)),
        )

    # --- user2 示範資料（10000 - 120 = 9880） ---
    nu2 = today + timedelta(days=5)
    tx_repo.add_transaction(user_id=u2, category_id=c2["影音娛樂"], title="Spotify",
                            amount=-149, cycle_unit="MONTH", start_date=minus_month(nu2),
                            necessity_stars=4)
    tx_repo.add_transaction(user_id=u2, category_id=c2["飲食"], title="午餐",
                            amount=-120, cycle_unit=None, start_date=d(0))