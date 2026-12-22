import tkinter as tk
from tkinter import ttk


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

BASE_HEADINGS = {
    "stars": "星級",
    "title": "名稱",
    "amount": "單期金額",
    "cycle": "週期",
    "start_date": "開始日期",
    "next_billing_date": "下次扣款日",
    "category": "分類",
    "status": "狀態",
}

CYCLE_DISPLAY = {
    None: "—",
    "DAY": "日",
    "WEEK": "週",
    "MONTH": "月",
    "YEAR": "年",
}


class TxTablePanel(ttk.Frame):
    def __init__(self, parent, on_sort, on_star_change):
        super().__init__(parent)
        self.on_sort = on_sort
        self.on_star_change = on_star_change
        self._rows_by_id = {}

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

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

        for col in COLUMNS:
            self.tree.heading(
                col,
                text=BASE_HEADINGS[col],
                command=lambda c=col: self.on_sort(c),
            )
            self.tree.column(
                col,
                width=widths[col],
                minwidth=45,
                anchor="w" if col in ("title", "category", "status") else "center",
                stretch=(col in ("title", "category", "status")),
            )

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        self.tree.tag_configure("urgent", background="#FFD6D6")
        self.tree.tag_configure("leakage", background="#FFF5CC")

        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-1>", self._on_double_click)

        ttk.Label(
            self,
            text="※ 淡紅底＝支出訂閱距扣款 ≤3 天　※ 淡黃底＝支出訂閱星級 ≤2　※ 雙擊星級欄切換 1~5 星",
            font=("Microsoft JhengHei", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def update_sort_indicator(self, sort_key, descending):
        for col, text in BASE_HEADINGS.items():
            if col == sort_key:
                arrow = " ↓" if descending else " ↑"
                self.tree.heading(
                    col,
                    text=text + arrow,
                    command=lambda c=col: self.on_sort(c),
                )
            else:
                self.tree.heading(
                    col,
                    text=text,
                    command=lambda c=col: self.on_sort(c),
                )

    def get_selected_tx_id(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    def clear_selection(self):
        selected = self.tree.selection()
        if selected:
            self.tree.selection_remove(*selected)

    def render(self, rows):
        selected = self.tree.selection()
        scroll = self.tree.yview()[0]
        self._rows_by_id = {}

        for item in self.tree.get_children():
            self.tree.delete(item)

        for row in rows:
            tx_id = int(row["tx_id"])
            iid = str(tx_id)
            self._rows_by_id[iid] = row

            stars = int(row.get("necessity_stars", 5))
            star_text = "★" * stars + "☆" * (5 - stars)
            amount_text = f"{int(row['amount']):+,}"
            cycle_text = CYCLE_DISPLAY.get(row.get("cycle_unit"), "—")
            start_text = row.get("start_date") or "—"
            next_text = row.get("display_next_billing") or "—"
            category_text = row.get("category_name") or "未分類"
            status_text = row.get("status_text") or (
                "啟用中" if int(row.get("is_active", 1)) == 1 else "已停用"
            )
            tag = row.get("row_tag")
            tags = (tag,) if tag else ()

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

        for sel in selected:
            if self.tree.exists(sel):
                self.tree.selection_set(sel)
                break
        self.tree.yview_moveto(scroll)

    def _on_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "heading":
            return None
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            self.clear_selection()
            return "break"
        return None

    def _on_double_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None
        if self.tree.identify_column(event.x) != "#1":
            return None
        row_id = self.tree.identify_row(event.y)
        if not row_id or row_id not in self._rows_by_id:
            return None
        row = self._rows_by_id[row_id]
        current = int(row.get("necessity_stars", 5))
        new_stars = 1 if current >= 5 else current + 1
        self.on_star_change(int(row["tx_id"]), new_stars)
        return "break"