# ==============================================================================
# 【大標題 1】右上控制表單積木
# ------------------------------------------------------------------------------
# 作用：輸入名稱／金額／分類／週期／開始日，提供新增、刪除、停用啟用與分類 +/-。
# 邊界（允許）：收集表單資料並回呼 Dashboard；不直接碰 DB。
# 邊界（嚴禁）：不可自己執行推演或重寫 SQL。
# ==============================================================================
import tkinter as tk
from tkinter import ttk
from tkcalendar import DateEntry
from ui.constants import FONT_FAMILY


class ControlFormPanel(ttk.LabelFrame):
    def __init__(self, parent, on_add, on_delete, on_toggle, on_add_cat, on_del_cat):
        super().__init__(parent, text="新增帳目")
        self.on_add, self.on_delete, self.on_toggle = on_add, on_delete, on_toggle
        self.on_add_cat, self.on_del_cat = on_add_cat, on_del_cat

        ttk.Label(self, text="名稱：").grid(row=0, column=0, sticky="e", pady=4, padx=4)
        self.title_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.title_var, width=20).grid(row=0, column=1, pady=4, padx=4)

        ttk.Label(self, text="金額：").grid(row=1, column=0, sticky="e", pady=4, padx=4)
        self.amount_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.amount_var, width=20).grid(row=1, column=1, pady=4, padx=4)

        ttk.Label(self, text="分類：").grid(row=2, column=0, sticky="e", pady=4, padx=4)
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(self, textvariable=self.category_var, width=18, state="normal")
        self.category_combo.grid(row=2, column=1, pady=4, padx=4, sticky="w")
        cat_btns = ttk.Frame(self)
        cat_btns.grid(row=2, column=2, padx=(0, 4))
        ttk.Button(cat_btns, text="+", width=3, command=lambda: self.on_add_cat(self.category_var.get())).pack(side="left")
        ttk.Button(cat_btns, text="-", width=3, command=lambda: self.on_del_cat(self.category_var.get())).pack(side="left", padx=(4, 0))

        ttk.Label(self, text="週期：").grid(row=3, column=0, sticky="e", pady=4, padx=4)
        self.cycle_var = tk.StringVar(value="月")
        ttk.Combobox(self, textvariable=self.cycle_var, values=["無", "日", "週", "月", "年"],
                     state="readonly", width=18).grid(row=3, column=1, pady=4, padx=4, sticky="w")

        ttk.Label(self, text="開始日期：").grid(row=4, column=0, sticky="e", pady=4, padx=4)
        self.date_entry = DateEntry(self, width=18, date_pattern="yyyy-mm-dd", locale="en_US")
        self.date_entry.grid(row=4, column=1, pady=4, padx=4, sticky="w")

        btns = ttk.Frame(self)
        btns.grid(row=5, column=0, columnspan=3, pady=8)
        ttk.Button(btns, text="新增", width=12, command=lambda: self.on_add(self.get_form_data())).pack(side="left", padx=4)
        ttk.Button(btns, text="刪除所選", width=12, command=self.on_delete).pack(side="left", padx=4)
        ttk.Button(btns, text="停用/啟用", width=12, command=self.on_toggle).pack(side="left", padx=4)

    def refresh_categories(self, cats):
        names = [c["name"] for c in cats]
        self.category_combo["values"] = names
        cur = self.category_var.get().strip()
        if names:
            if not cur or cur not in names:
                self.category_var.set(names[0])
        else:
            self.category_var.set("")

    def get_form_data(self):
        return {
            "title": self.title_var.get().strip(),
            "amount_raw": self.amount_var.get().strip(),
            "category_name": self.category_var.get().strip(),
            "cycle_label": self.cycle_var.get(),
            "start_date": self.date_entry.get(),
        }

    def clear_inputs(self):
        self.title_var.set("")
        self.amount_var.set("")