from datetime import date
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from tkcalendar import Calendar

import core


CYCLE_OPTIONS = {
    "單次": None,
    "日": "DAY",
    "週": "WEEK",
    "月": "MONTH",
    "年": "YEAR",
}


class ControlFormPanel(ttk.LabelFrame):
    def __init__(self, parent, on_add, on_delete, on_toggle, on_add_cat, on_del_cat):
        super().__init__(parent, text="新增帳目")
        self.on_add = on_add
        self.on_delete = on_delete
        self.on_toggle = on_toggle
        self.on_add_cat = on_add_cat
        self.on_del_cat = on_del_cat

        ttk.Label(self, text="名稱：").grid(row=0, column=0, sticky="e", pady=4, padx=4)
        self.title_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.title_var, width=20).grid(
            row=0, column=1, pady=4, padx=4
        )

        ttk.Label(self, text="類型：").grid(row=1, column=0, sticky="e", pady=4, padx=4)
        type_frame = ttk.Frame(self)
        type_frame.grid(row=1, column=1, pady=4, padx=4, sticky="w")
        self.kind_var = tk.StringVar(value="EXPENSE")
        ttk.Radiobutton(type_frame, text="支出", variable=self.kind_var, value="EXPENSE").pack(
            side="left"
        )
        ttk.Radiobutton(type_frame, text="收入", variable=self.kind_var, value="INCOME").pack(
            side="left", padx=(8, 0)
        )

        ttk.Label(self, text="金額：").grid(row=2, column=0, sticky="e", pady=4, padx=4)
        self.amount_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.amount_var, width=20).grid(
            row=2, column=1, pady=4, padx=4
        )

        ttk.Label(self, text="分類：").grid(row=3, column=0, sticky="e", pady=4, padx=4)
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(
            self, textvariable=self.category_var, width=18, state="normal"
        )
        self.category_combo.grid(row=3, column=1, pady=4, padx=4, sticky="w")

        cat_btns = ttk.Frame(self)
        cat_btns.grid(row=3, column=2, padx=(0, 4))
        ttk.Button(cat_btns, text="+", width=3, command=self._handle_add_category).pack(
            side="left"
        )
        ttk.Button(cat_btns, text="-", width=3, command=self._handle_delete_category).pack(
            side="left", padx=(4, 0)
        )

        ttk.Label(self, text="週期：").grid(row=4, column=0, sticky="e", pady=4, padx=4)
        self.cycle_var = tk.StringVar(value="單次")
        ttk.Combobox(
            self,
            textvariable=self.cycle_var,
            values=list(CYCLE_OPTIONS.keys()),
            state="readonly",
            width=18,
        ).grid(row=4, column=1, pady=4, padx=4, sticky="w")

        ttk.Label(self, text="開始日期：").grid(row=5, column=0, sticky="e", pady=4, padx=4)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(self, textvariable=self.date_var, width=20).grid(
            row=5, column=1, pady=4, padx=4, sticky="w"
        )
        ttk.Button(self, text="日曆", width=6, command=self._open_calendar).grid(
            row=5, column=2, padx=(0, 4)
        )

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=6, column=0, columnspan=3, pady=8)
        ttk.Button(btn_frame, text="新增", width=12, command=self._submit_add).pack(
            side="left", padx=4
        )
        ttk.Button(btn_frame, text="刪除所選", width=12, command=self.on_delete).pack(
            side="left", padx=4
        )
        ttk.Button(btn_frame, text="停用/啟用", width=12, command=self.on_toggle).pack(
            side="left", padx=4
        )

    def set_categories(self, names, selected=None):
        self.category_combo["values"] = names
        current = selected if selected is not None else self.category_var.get().strip()
        if names:
            if current in names:
                self.category_var.set(current)
            else:
                self.category_var.set(names[0])
        else:
            self.category_var.set("")

    def clear_inputs(self):
        self.title_var.set("")
        self.amount_var.set("")

    def _open_calendar(self):
        dlg = tk.Toplevel(self)
        dlg.title("選擇日期")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        try:
            picked = core.as_date(self.date_var.get().strip())
        except ValueError:
            picked = date.today()

        cal = Calendar(
            dlg,
            selectmode="day",
            year=picked.year,
            month=picked.month,
            day=picked.day,
            date_pattern="yyyy-mm-dd",
            locale="en_US",
        )
        cal.pack(padx=10, pady=(10, 6))

        def confirm():
            self.date_var.set(cal.get_date())
            dlg.destroy()

        ttk.Button(dlg, text="確定", width=10, command=confirm).pack(pady=(0, 10))

    def _submit_add(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("提示", "請輸入項目名稱")
            return

        category_name = self.category_var.get().strip()
        if not category_name:
            messagebox.showwarning("提示", "請選擇或輸入分類")
            return

        try:
            amount = core.normalize_amount(self.kind_var.get(), self.amount_var.get())
        except ValueError as err:
            messagebox.showwarning("金額錯誤", str(err))
            return

        try:
            start_date = core.as_date(self.date_var.get().strip()).isoformat()
        except ValueError:
            messagebox.showwarning("日期錯誤", "日期格式必須為 YYYY-MM-DD")
            return

        cycle_unit = CYCLE_OPTIONS.get(self.cycle_var.get())

        self.on_add(
            {
                "title": title,
                "amount": amount,
                "category_name": category_name,
                "cycle_unit": cycle_unit,
                "start_date": start_date,
            }
        )

    def _handle_add_category(self):
        name = simpledialog.askstring("新增分類", "請輸入分類名稱：", parent=self)
        if name is None:
            return
        clean = name.strip()
        if not clean:
            messagebox.showwarning("提示", "分類名稱不可為空")
            return
        self.on_add_cat(clean)

    def _handle_delete_category(self):
        name = self.category_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "請先選擇要刪除的分類")
            return
        self.on_del_cat(name)