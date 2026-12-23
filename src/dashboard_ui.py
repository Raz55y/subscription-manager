from datetime import date  # 匯入純日期工具，用來取得系統今日日期
import tkinter as tk       # 匯入 Tkinter 基礎 GUI 套件
from tkinter import ttk, messagebox  # 匯入現代化元件庫 ttk 與彈跳訊息視窗

import core  # 匯入核心計算與規則模組
import db    # 匯入 SQLite 資料庫操作模組
from form_panel import ControlFormPanel  # 匯入右上角新增/操作表單面板
from pie_panel import VaultPiePanel      # 匯入右下角餘額與圓餅圖面板
from table_panel import TxTablePanel     # 匯入左側帳目列表表格面板


# 主畫面：組裝左右三大面板，並協調 db 資料庫與 core 運算邏輯
class DashboardFrame(ttk.Frame):
    def __init__(self, parent, app, user):
        super().__init__(parent)        # 初始化外層 Frame 容器
        self.app = app                  # 保存主程式參考（用來取得資料庫連線與切換登入頁）
        self.user = user                # 保存當前登入用戶的完整資訊字典
        self.user_id = user["user_id"]  # 取出當前用戶編號，供所有資料庫查詢使用
        self.today = date.today()       # 記錄今日日期作為所有計算基準

        self.period = "MONTH"           # 預設統計區間為「月」
        self.pie_mode = "expense"       # 預設圓餅圖顯示「支出」
        self.sort_key = None            # 預設表格不指定排序欄位（依建立順序倒序）
        self.sort_desc = False          # 預設排序方向為升冪（False）

        self._build_topbar()            # 建立頂部帳號與登出列
        self._build_body()              # 建立主體左側表格與右側捲動面板
        self.refresh()                  # 載入資料並執行第一次完整畫面渲染

    # 建立頂部橫條：左側顯示帳號名稱，右側放置登出按鈕
    def _build_topbar(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Label(
            top,
            text=f"帳號：{self.user['username']}",
            font=("Microsoft JhengHei", 13, "bold"),
        ).pack(side="left")
        ttk.Button(top, text="切換帳號 / 登出", command=self.app.show_login).pack(
            side="right"
        )

    # 建立主體版面：左側自動伸縮表格 + 右側固定寬度且可垂直捲動的操作與圖表區
    def _build_body(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        body.grid_rowconfigure(0, weight=1)     # 讓第 0 列隨視窗高度自動伸展
        body.grid_columnconfigure(0, weight=1)  # 讓第 0 欄（左側表格）隨視窗寬度自動伸展

        # 建立左側表格面板，並傳入排序與雙擊改星級的回呼函式
        self.table_panel = TxTablePanel(body, self._on_sort, self._on_star_change)
        self.table_panel.grid(row=0, column=0, sticky="nsew")

        # 建立右側外框並固定寬度為 340 像素，避免被內部元件撐寬
        right_outer = ttk.Frame(body, width=340)
        right_outer.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        right_outer.grid_propagate(False)
        right_outer.grid_rowconfigure(0, weight=1)
        right_outer.grid_columnconfigure(0, weight=1)

        # 使用 Canvas 搭配 Scrollbar 實作右側欄垂直捲動功能（適應小螢幕高度）
        background = ttk.Style().lookup("TFrame", "background") or "#f0f0f0"
        canvas = tk.Canvas(right_outer, highlightthickness=0, borderwidth=0, bg=background)
        vsb = ttk.Scrollbar(right_outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # 在畫布內建立真正承載表單與圓餅圖的內層容器
        right_inner = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=right_inner, anchor="nw")
        right_inner.bind(
            "<Configure>",
            lambda event: canvas.configure(scrollregion=canvas.bbox("all")),  # 內容高度改變時更新捲動範圍
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(window_id, width=event.width),  # 畫布縮放時同步調整內層寬度
        )

        # 建立右上角控制表單面板，並綁定各項按鈕事件
        self.form_panel = ControlFormPanel(
            right_inner,
            self._on_add,
            self._on_delete,
            self._on_toggle,
            self._on_add_category,
            self._on_delete_category,
        )
        self.form_panel.pack(fill="x", padx=6, pady=(0, 8))

        # 建立右下角餘額與圓餅圖面板，並綁定區間與收支切換事件
        self.pie_panel = VaultPiePanel(
            right_inner,
            self._on_period_change,
            self._on_pie_mode_change,
        )
        self.pie_panel.pack(fill="x")

    # 單一刷新中樞：向 db 讀取最新資料 -> 交給 core 計算規則 -> 同步重畫三大面板
    def refresh(self):
        transactions = db.list_transactions(self.app.conn, self.user_id)  # 撈出該用戶所有帳目
        rows = core.analyze_alerts(transactions, self.today)              # 計算下次扣款日與紅黃警告標籤

        if self.sort_key is not None:                                     # 若有指定排序欄位則進行排序
            rows = core.sort_rows(rows, self.sort_key, self.sort_desc)

        self.table_panel.render(rows)                                     # 重畫左側帳目表格

        categories = db.list_categories(self.app.conn, self.user_id)      # 撈出最新分類清單
        self.form_panel.set_categories([c["name"] for c in categories])   # 更新表單分類下拉選單

        balance = db.get_balance(self.app.conn, self.user_id)             # 計算實際帳面餘額
        recorded_net = core.sum_net_single(transactions, self.period, self.today)  # 計算過去區間單次淨額
        subscription_net = core.sum_net_subscription(
            transactions, self.period, self.today
        )                                                                 # 計算未來區間預估訂閱支出

        self.pie_panel.set_period(self.period)                            # 更新區間按鈕選取樣式
        self.pie_panel.set_mode(self.pie_mode)                            # 更新收支按鈕選取樣式
        self.pie_panel.update_summary(balance, recorded_net, subscription_net)  # 更新上方三行金額文字

        totals = core.category_totals(transactions, self.period, self.today)    # 彙整各分類收支總額
        items = totals["expense" if self.pie_mode == "expense" else "income"]
        self.pie_panel.draw_pie(items, self.pie_mode)                     # 重畫圓餅圖

    # 點擊表格欄位標題時切換排序欄位或反轉升降冪
    def _on_sort(self, column):
        if self.sort_key == column:
            self.sort_desc = not self.sort_desc  # 點同一欄則反轉排序方向
        else:
            self.sort_key = column               # 點新欄位則切換欄位並預設升冪
            self.sort_desc = False
        self.table_panel.update_sort_indicator(self.sort_key, self.sort_desc)
        self.refresh()

    # 雙擊表格星級欄後更新資料庫星級並刷新畫面
    def _on_star_change(self, tx_id, new_stars):
        if db.update_stars(self.app.conn, tx_id, new_stars):
            self.refresh()

    # 表單送出新增帳目：先取得或建立分類 ID，再寫入帳目並刷新畫面
    def _on_add(self, payload):
        category_id, err = db.add_category(
            self.app.conn, self.user_id, payload["category_name"]
        )
        if err:
            messagebox.showerror("錯誤", err)
            return

        db.add_transaction(
            self.app.conn,
            user_id=self.user_id,
            title=payload["title"],
            amount=payload["amount"],
            category_id=category_id,
            cycle_unit=payload["cycle_unit"],
            cycle_interval=1,
            start_date=payload["start_date"],
            necessity_stars=5,
        )
        self.form_panel.clear_inputs()  # 清空名稱與金額輸入框
        self.refresh()

    # 取得左側表格目前選取的帳目完整字典；未選取則跳出提示
    def _selected_transaction(self):
        tx_id = self.table_panel.get_selected_tx_id()
        if tx_id is None:
            messagebox.showinfo("提示", "請先選取一筆項目")
            return None
        transactions = db.list_transactions(self.app.conn, self.user_id)
        for tx in transactions:
            if int(tx["tx_id"]) == tx_id:
                return tx
        return None

    # 點擊「刪除所選」按鈕：二次確認後永久刪除該筆帳目
    def _on_delete(self):
        tx = self._selected_transaction()
        if not tx:
            return
        confirmed = messagebox.askokcancel(
            "確認刪除",
            f"確定永久刪除「{tx['title']}」？\n刪除後無法復原。",
        )
        if not confirmed:
            return
        db.delete_transaction(self.app.conn, int(tx["tx_id"]))
        self.refresh()

    # 點擊「停用/啟用」按鈕：切換訂閱狀態（單次帳目會跳出提示擋下）
    def _on_toggle(self):
        tx = self._selected_transaction()
        if not tx:
            return
        ok, err = db.toggle_subscription(
            self.app.conn,
            int(tx["tx_id"]),
            self.today.isoformat(),
        )
        if not ok:
            messagebox.showwarning("提示", err)
            return
        self.refresh()

    # 點擊分類旁的「+」按鈕新增分類
    def _on_add_category(self, name):
        _, err = db.add_category(self.app.conn, self.user_id, name)
        if err:
            messagebox.showerror("錯誤", err)
            return
        self.refresh()

    # 點擊分類旁的「-」按鈕刪除分類（相關帳目會改為未分類）
    def _on_delete_category(self, name):
        categories = db.list_categories(self.app.conn, self.user_id)
        target = None
        for category in categories:
            if category["name"] == name:
                target = category
                break

        if target is None:
            messagebox.showwarning("提示", f"找不到分類「{name}」")
            return

        confirmed = messagebox.askokcancel(
            "確認刪除分類",
            f"確定刪除分類「{name}」？\n使用此分類的帳目會保留並改為「未分類」。",
        )
        if not confirmed:
            return

        db.delete_category(self.app.conn, self.user_id, target["category_id"])
        self.refresh()

    # 切換統計區間（日/週/月/年）並刷新圖表
    def _on_period_change(self, period):
        self.period = period
        self.refresh()

    # 切換圓餅圖顯示模式（支出/收入）並刷新圖表
    def _on_pie_mode_change(self, mode):
        self.pie_mode = mode
        self.refresh()