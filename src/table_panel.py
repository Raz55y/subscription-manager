import tkinter as tk       # 匯入 Tkinter 基礎 GUI 套件
from tkinter import ttk  # 匯入現代化元件庫 ttk（使用 Treeview 表格與 Scrollbar）


# 表格 8 個欄位的內部識別代號（由左至右排列）
COLUMNS = (
    "stars",
    "title",
    "amount",
    "cycle",
    "start_date",
    "next_billing_date",
    "category",
    "status",
)

# 表格欄位代號對應的中文顯示標題（用來還原排序箭頭）
BASE_HEADINGS = {
    "stars": "星級",
    "title": "名稱",
    "amount": "金額",
    "cycle": "週期",
    "start_date": "開始日期",
    "next_billing_date": "扣款日期(推測)",
    "category": "分類",
    "status": "狀態",
}

# 資料庫週期代碼轉成表格顯示的中文簡稱
CYCLE_DISPLAY = {
    None: "—",
    "DAY": "日",
    "WEEK": "週",
    "MONTH": "月",
    "YEAR": "年",
}


# 左側帳目列表表格面板：支援欄位點擊排序、紅黃警告底色與雙擊切換星級
class TxTablePanel(ttk.Frame):
    def __init__(self, parent, on_sort, on_star_change):
        super().__init__(parent)
        self.on_sort = on_sort                # 保存點擊標題排序的回呼函式
        self.on_star_change = on_star_change  # 保存雙擊修改星級的回呼函式
        self._rows_by_id = {}                 # 快取目前畫面上各列（tx_id）的完整資料字典

        self.grid_rowconfigure(0, weight=1)     # 讓第 0 列（表格本體）隨視窗高度自動伸展
        self.grid_columnconfigure(0, weight=1)  # 讓第 0 欄（表格本體）隨視窗寬度自動伸展

        # 建立 Treeview 表格元件（show="headings" 隱藏最左側預設樹狀空白欄）
        self.tree = ttk.Treeview(self, columns=COLUMNS, show="headings", height=18)
        widths = {
            "stars": 90,
            "title": 150,
            "amount": 85,
            "cycle": 60,
            "start_date": 100,
            "next_billing_date": 120,
            "category": 100,
            "status": 140,
        }

        # 逐欄設定表頭文字、點擊排序事件、欄寬與對齊方式
        for col in COLUMNS:
            self.tree.heading(
                col,
                text=BASE_HEADINGS[col],
                command=lambda c=col: self.on_sort(c),  # 使用 c=col 鎖定當下迴圈的欄位名稱
            )
            self.tree.column(
                col,
                width=widths[col],
                minwidth=45,
                anchor="w" if col in ("title", "category", "status") else "center",  # 文字靠左、數值日期置中
                stretch=(col in ("title", "category", "status")),                    # 視窗拉寬時僅伸展文字欄位
            )

        # 建立右側垂直捲軸並與表格雙向綁定
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # 註冊兩組警告列底色標籤（淡紅：即將扣款；淡黃：低星級訂閱）
        self.tree.tag_configure("urgent", background="#FFD6D6")
        self.tree.tag_configure("leakage", background="#FFF5CC")

        # 綁定滑鼠單擊（點空白取消選取）與雙擊（星級欄切換星數）事件
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-1>", self._on_double_click)

        # 表格底部操作與顏色圖例說明列
        ttk.Label(
            self,
            text="※ 淡紅底＝支出訂閱距扣款 ≤3 天 ※ 淡黃底＝支出訂閱星級 ≤2 ※ 雙擊星級欄切換 1~5 星",
            font=("Microsoft JhengHei", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

    # 更新表頭排序方向箭頭（↑ 升冪 / ↓ 降冪），並清除其他欄位的舊箭頭
    def update_sort_indicator(self, sort_key, descending):
        for col, text in BASE_HEADINGS.items():
            if col == sort_key:
                arrow = " ↓" if descending else " ↑"
                self.tree.heading(col, text=text + arrow)
            else:
                self.tree.heading(col, text=text)

    # 取得目前使用者在表格選取的帳目編號（tx_id），未選取則回傳 None
    def get_selected_tx_id(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    # 取消表格目前的列選取狀態
    def clear_selection(self):
        selected = self.tree.selection()
        if selected:
            self.tree.selection_remove(*selected)

    # 重新渲染表格內容，並保留刷新前的選取列與捲動軸位置
    def render(self, rows):
        selected = self.tree.selection()   # 記錄刷新前的選取狀態
        scroll = self.tree.yview()[0]      # 記錄刷新前的垂直捲動比例
        self._rows_by_id = {}

        for item in self.tree.get_children():  # 清空舊的表格資料列
            self.tree.delete(item)

        for row in rows:
            tx_id = int(row["tx_id"])
            iid = str(tx_id)               # 直接以資料庫 tx_id 字串作為表格列識別碼
            self._rows_by_id[iid] = row

            stars = int(row["necessity_stars"])
            star_text = "★" * stars + "☆" * (5 - stars)        # 將星級數字轉成實心與空心星星字串
            amount_text = f"{int(row['amount']):,}"              # 金額加上千分位逗號
            cycle_text = CYCLE_DISPLAY[row["cycle_unit"]]        # 週期代碼轉中文
            start_text = row["start_date"]
            next_text = row["display_next_billing"] or "—"       # 單次帳目無下次扣款日，顯示破折號
            category_text = row["category_name"]
            status_text = row["status_text"]
            tag = row["row_tag"]
            tags = (tag,) if tag else ()                         # 套用紅底或黃底樣式標籤

            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    star_text,
                    row["title"],
                    amount_text,
                    cycle_text,
                    start_text,
                    next_text,
                    category_text,
                    status_text,
                ),
                tags=tags,
            )

        # 若原本選取的資料列仍存在，則恢復選取高亮與原本的捲動位置
        for sel in selected:
            if self.tree.exists(sel):
                self.tree.selection_set(sel)
                break
        self.tree.yview_moveto(scroll)

    # 滑鼠左鍵單擊事件：若點擊表格下方空白處則自動取消選取
    def _on_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "heading":
            return None
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            self.clear_selection()
            return "break"
        return None

    # 滑鼠左鍵雙擊事件：若雙擊第 1 欄（星級欄），則將星數在 1～5 之間循環加 1
    def _on_double_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None
        if self.tree.identify_column(event.x) != "#1":  # #1 代表最左側第一欄（星級）
            return None
        row_id = self.tree.identify_row(event.y)
        if not row_id or row_id not in self._rows_by_id:
            return None
        row = self._rows_by_id[row_id]
        current = int(row["necessity_stars"])
        new_stars = 1 if current >= 5 else current + 1  # 5 星再雙擊會回到 1 星
        self.on_star_change(int(row["tx_id"]), new_stars)
        return "break"