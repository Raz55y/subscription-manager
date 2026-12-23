from datetime import date  # 匯入純日期工具，用來設定預設開始日期
import tkinter as tk       # 匯入 Tkinter 基礎 GUI 套件
from tkinter import ttk, messagebox, simpledialog  # 匯入現代化元件、訊息框與簡易輸入彈窗
from tkcalendar import Calendar  # 匯入第三方日曆選擇器元件

import core  # 匯入核心驗證與日期轉換模組


# 介面中文週期選項與資料庫英文代碼的對照表
CYCLE_OPTIONS = {
    "單次": None,
    "日": "DAY",
    "週": "WEEK",
    "月": "MONTH",
    "年": "YEAR",
}


# 右上角控制表單面板：提供帳目輸入欄位、日曆選單、送出前驗證與分類增刪按鈕
class ControlFormPanel(ttk.LabelFrame):
    def __init__(self, parent, on_add, on_delete, on_toggle, on_add_cat, on_del_cat):
        super().__init__(parent, text="新增帳目")  # 建立帶標題外框的容器
        self.on_add = on_add          # 保存新增帳目的回呼函式
        self.on_delete = on_delete    # 保存刪除帳目的回呼函式
        self.on_toggle = on_toggle    # 保存停用/啟用訂閱的回呼函式
        self.on_add_cat = on_add_cat  # 保存新增分類的回呼函式
        self.on_del_cat = on_del_cat  # 保存刪除分類的回呼函式

        # 第 0 列：項目名稱輸入框
        ttk.Label(self, text="名稱：").grid(row=0, column=0, sticky="e", pady=4, padx=4)
        self.title_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.title_var, width=20).grid(
            row=0, column=1, pady=4, padx=4
        )

        # 第 1 列：支出 / 收入單選按鈕（共用 kind_var 達成互斥單選）
        ttk.Label(self, text="類型：").grid(row=1, column=0, sticky="e", pady=4, padx=4)
        type_frame = ttk.Frame(self)
        type_frame.grid(row=1, column=1, pady=4, padx=4, sticky="w")
        self.kind_var = tk.StringVar(value="EXPENSE")  # 預設選取支出
        ttk.Radiobutton(type_frame, text="支出", variable=self.kind_var, value="EXPENSE").pack(
            side="left"
        )
        ttk.Radiobutton(type_frame, text="收入", variable=self.kind_var, value="INCOME").pack(
            side="left", padx=(8, 0)
        )

        # 第 2 列：金額輸入框
        ttk.Label(self, text="金額：").grid(row=2, column=0, sticky="e", pady=4, padx=4)
        self.amount_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.amount_var, width=20).grid(
            row=2, column=1, pady=4, padx=4
        )

        # 第 3 列：分類下拉選單（state="normal" 允許下拉選擇或直接打字建新分類）+ 增刪按鈕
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

        # 第 4 列：週期下拉選單（state="readonly" 限制只能從五種預設選項挑選）
        ttk.Label(self, text="週期：").grid(row=4, column=0, sticky="e", pady=4, padx=4)
        self.cycle_var = tk.StringVar(value="單次")
        ttk.Combobox(
            self,
            textvariable=self.cycle_var,
            values=list(CYCLE_OPTIONS.keys()),
            state="readonly",
            width=18,
        ).grid(row=4, column=1, pady=4, padx=4, sticky="w")

        # 第 5 列：開始日期輸入框（預設今天）+ 日曆彈窗按鈕
        ttk.Label(self, text="開始日期：").grid(row=5, column=0, sticky="e", pady=4, padx=4)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(self, textvariable=self.date_var, width=20).grid(
            row=5, column=1, pady=4, padx=4, sticky="w"
        )
        ttk.Button(self, text="日曆", width=6, command=self._open_calendar).grid(
            row=5, column=2, padx=(0, 4)
        )

        # 第 6 列：主要操作按鈕列（新增、刪除所選、停用/啟用）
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

    # 更新分類下拉清單選項，並盡量保留使用者原本選取的分類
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

    # 新增帳目成功後清空名稱與金額欄位，方便連續記帳
    def clear_inputs(self):
        self.title_var.set("")
        self.amount_var.set("")

    # 開啟模態日曆彈窗供使用者點選日期
    def _open_calendar(self):
        dlg = tk.Toplevel(self)
        dlg.title("選擇日期")
        dlg.resizable(False, False)  # 禁止縮放視窗大小
        dlg.transient(self)          # 設為主視窗的附屬視窗
        dlg.grab_set()               # 鎖定焦點，關閉日曆前不可操作主視窗

        try:
            picked = core.as_date(self.date_var.get().strip())  # 嘗試讀取框內現有日期
        except ValueError:
            picked = date.today()                               # 格式不符則預設跳到今天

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
            self.date_var.set(cal.get_date())  # 將選取的日期寫回輸入框
            dlg.destroy()                      # 關閉日曆視窗

        ttk.Button(dlg, text="確定", width=10, command=confirm).pack(pady=(0, 10))

    # 點擊「新增」按鈕：執行四道欄位防呆驗證後，將資料打包傳回 dashboard_ui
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
            amount = core.normalize_amount(self.kind_var.get(), self.amount_var.get())  # 驗證並轉正負號
        except ValueError as err:
            messagebox.showwarning("金額錯誤", str(err))
            return

        try:
            start_date = core.as_date(self.date_var.get().strip()).isoformat()  # 驗證日期格式
        except ValueError:
            messagebox.showwarning("日期錯誤", "日期格式必須為 YYYY-MM-DD")
            return

        cycle_unit = CYCLE_OPTIONS.get(self.cycle_var.get())  # 將中文週期轉為資料庫代碼

        self.on_add(
            {
                "title": title,
                "amount": amount,
                "category_name": category_name,
                "cycle_unit": cycle_unit,
                "start_date": start_date,
            }
        )

    # 點擊分類「+」按鈕：彈出輸入對話框新增自訂分類
    def _handle_add_category(self):
        name = simpledialog.askstring("新增分類", "請輸入分類名稱：", parent=self)
        if name is None:  # 使用者按取消
            return
        clean = name.strip()
        if not clean:
            messagebox.showwarning("提示", "分類名稱不可為空")
            return
        self.on_add_cat(clean)

    # 點擊分類「-」按鈕：刪除目前選取的分類
    def _handle_delete_category(self):
        name = self.category_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "請先選擇要刪除的分類")
            return
        self.on_del_cat(name)