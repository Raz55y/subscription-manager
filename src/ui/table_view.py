# ==============================================================================
# 【大標題 1】左側總表積木
# ------------------------------------------------------------------------------
# 作用：8 欄 Treeview、表頭升降冪、雙擊星星、紅黃底色、取消選取、阻斷分隔線雙箭頭。
# 邊界（允許）：畫面渲染與事件座標換算；回呼通知 Dashboard。
# 邊界（嚴禁）：不可寫 SQL、不可自己算推演。
# ==============================================================================
import tkinter as tk
from tkinter import ttk, font as tkfont
from ui.constants import FONT_FAMILY, COLOR_URGENT, COLOR_LEAKAGE, CYCLE_DISPLAY

COLUMNS = ("stars", "title", "amount", "cycle", "start_date",
           "next_billing_date", "category", "status")
BASE_HEADINGS = {
    "stars": "星級", "title": "名稱", "amount": "金額", "cycle": "週期",
    "start_date": "開始日期", "next_billing_date": "扣款日期(推測)",
    "category": "分類", "status": "狀態",
}
SORT_MAP = {
    "stars": "necessity_stars", "title": "title", "amount": "amount",
    "cycle": "cycle_unit", "start_date": "start_date",
    "next_billing_date": "next_billing_date", "category": "category_name", "status": "status",
}


class TxTablePanel(ttk.Frame):
    def __init__(self, parent, on_sort, on_star_change):
        super().__init__(parent)
        self.on_sort = on_sort
        self.on_star_change = on_star_change
        self.star_font = tkfont.Font(family=FONT_FAMILY, size=10)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(self, columns=COLUMNS, show="headings", height=18)
        widths = {"stars": 95, "title": 150, "amount": 85, "cycle": 55,
                  "start_date": 95, "next_billing_date": 115, "category": 100, "status": 140}
        for col in COLUMNS:
            self.tree.heading(col, text=BASE_HEADINGS[col],
                              command=lambda c=col: self.on_sort(SORT_MAP[c]))
            self.tree.column(col, width=widths[col], minwidth=45,
                             anchor="w" if col in ("title", "category", "status") else "center",
                             stretch=(col in ("title", "category", "status")))

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        self.tree.tag_configure("urgent", background=COLOR_URGENT)
        self.tree.tag_configure("leakage", background=COLOR_LEAKAGE)
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Motion>", self._on_motion)
        self.tree.bind("<Leave>", self._on_leave)

        ttk.Label(self, text="※ 淡紅底＝支出週期距扣款 ≤3 天　※ 淡黃底＝支出週期且星級 ≤2 星　※ 雙擊星星改星等，點空白取消選取",
                  font=(FONT_FAMILY, 9)).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def update_headings(self, sort_by, sort_desc):
        reverse = {v: k for k, v in SORT_MAP.items()}
        active = reverse.get(sort_by)
        for col, text in BASE_HEADINGS.items():
            arrow = (" ↓" if sort_desc else " ↑") if col == active else ""
            self.tree.heading(col, text=text + arrow, command=lambda c=col: self.on_sort(SORT_MAP[c]))

    def get_selected_tx_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def render(self, txs):
        selected = self.tree.selection()
        scroll = self.tree.yview()[0]
        for item in self.tree.get_children():
            self.tree.delete(item)
        for tx in txs:
            tx_id = int(tx["tx_id"])
            stars = int(tx["necessity_stars"] or 5)
            star_text = "★" * stars + "☆" * (5 - stars)
            amount = float(tx["amount"])
            amount_text = f"{amount:,.0f}" if abs(amount - round(amount)) < 1e-9 else f"{amount:,.2f}"
            cycle_text = CYCLE_DISPLAY.get(tx["cycle_unit"], "—")
            start_text = tx["start_date"] or "—"
            next_text = tx.get("display_next_billing") or "—"
            cat_text = tx["category_name"] or "未分類"
            status_text = "啟用中" if int(tx["is_active"]) == 1 else f"已停用（閒置 {tx.get('inactive_days')} 天）"
            tags = ("urgent",) if tx.get("is_urgent") else (("leakage",) if tx.get("is_leakage") else ())
            self.tree.insert("", "end", iid=str(tx_id),
                             values=(star_text, tx["title"], amount_text, cycle_text,
                                     start_text, next_text, cat_text, status_text), tags=tags)
        for sel in selected:
            if self.tree.exists(sel):
                self.tree.selection_set(sel)
                break
        self.tree.yview_moveto(scroll)

    def apply_star_inplace(self, tx_id, stars, is_urgent, is_leakage):
        iid = str(tx_id)
        if not self.tree.exists(iid):
            return
        vals = list(self.tree.item(iid, "values"))
        vals[0] = "★" * stars + "☆" * (5 - stars)
        tags = ("urgent",) if is_urgent else (("leakage",) if is_leakage else ())
        self.tree.item(iid, values=tuple(vals), tags=tags)

    # --- 小標題：事件防呆 ---
    # 作用：分隔線不出現雙箭頭；空白或已選列取消選取；表頭放行排序
    def _on_motion(self, event):
        if self.tree.identify_region(event.x, event.y) == "separator":
            self.tree.config(cursor="arrow")
            return "break"
        if str(self.tree.cget("cursor")) != "":
            self.tree.config(cursor="")
        return None

    def _on_leave(self, event):
        if str(self.tree.cget("cursor")) != "":
            self.tree.config(cursor="")

    def _on_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region == "heading":
            return None
        if region == "separator":
            return "break"
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            cur = self.tree.selection()
            if cur:
                self.tree.selection_remove(*cur)
            return "break"
        return None

    def _calc_stars(self, row_id, event_x):
        bbox = self.tree.bbox(row_id, "#1")
        if not bbox:
            return None
        x, y, w, h = bbox
        text_w = max(1, self.star_font.measure("★★★★★"))
        start_x = x + max(0.0, (w - text_w) / 2.0)
        if event_x <= start_x:
            return 1
        if event_x >= start_x + text_w:
            return 5
        return max(1, min(5, int((event_x - start_x) / text_w * 5) + 1))

    def _on_double_click(self, event):
        if self.tree.identify("region", event.x, event.y) != "cell":
            return None
        if self.tree.identify_column(event.x) != "#1":
            return None
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return None
        stars = self._calc_stars(row_id, event.x)
        if stars is not None:
            self.on_star_change(int(row_id), stars)
        return "break"