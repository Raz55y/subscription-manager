# ==============================================================================
# 【大標題 1】主畫面協調器
# ------------------------------------------------------------------------------
# 作用：把左表格、右表單、右下金庫圓餅拼起來，唯一呼叫 repo / engine 的地方。
# 邊界（允許）：接收子積木回呼、呼叫資料層與邏輯層、分發資料刷新。
# 邊界（嚴禁）：不可寫 SQL 細節；不可自己畫表格或圓餅細節。
# ==============================================================================
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from logic.alerts import analyze_alerts
from logic.projector import CashFlowEngine
from logic.sorter import TreeSorter
from ui.constants import PERIOD_LABELS, CYCLE_LABELS
from ui.table_view import TxTablePanel
from ui.form_view import ControlFormPanel
from ui.vault_pie_view import VaultPiePanel


class DashboardFrame(ttk.Frame):
    def __init__(self, parent, app, user):
        super().__init__(parent)
        self.app, self.user = app, user
        self.user_id = user["user_id"]
        self.engine = CashFlowEngine()

        self.current_period = "MONTH"
        self.sort_by, self.sort_desc = None, False
        self.pie_mode = "expense"
        self.all_txs = []

        self._build_topbar()
        self._build_body()
        self._load_data()

    def _build_topbar(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Label(top, text=f"帳號：{self.user['username']}",
                  font=("Microsoft JhengHei", 13, "bold")).pack(side="left")
        ttk.Button(top, text="切換帳號 / 登出", command=self.app.show_login).pack(side="right")

    def _build_body(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)

        # 左側總表
        self.table_panel = TxTablePanel(body, self._on_sort, self._on_star_change)
        self.table_panel.grid(row=0, column=0, sticky="nsew")

        # 右側可滾動面板
        right_outer = ttk.Frame(body, width=340)
        right_outer.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        right_outer.grid_propagate(False)
        right_outer.grid_rowconfigure(0, weight=1)
        right_outer.grid_columnconfigure(0, weight=1)

        bg = ttk.Style().lookup("TFrame", "background") or "#f0f0f0"
        canvas = tk.Canvas(right_outer, highlightthickness=0, borderwidth=0, bg=bg)
        vsb = ttk.Scrollbar(right_outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        right = ttk.Frame(canvas)
        win = canvas.create_window((0, 0), window=right, anchor="nw")
        right.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))

        self.form_panel = ControlFormPanel(
            right, self._on_add, self._on_delete, self._on_toggle,
            self._on_add_category, self._on_delete_category,
        )
        self.form_panel.pack(fill="x", padx=6, pady=(0, 8))

        self.vault_pie = VaultPiePanel(right, self._set_period, self._set_pie_mode)
        self.vault_pie.pack(fill="x")

    # --- 小標題：事件回呼 ---
    def _set_period(self, label):
        self.current_period = PERIOD_LABELS.get(label, "MONTH")
        self._refresh_vault_and_pie()

    def _set_pie_mode(self, mode):
        self.pie_mode = mode
        self.vault_pie.set_mode_ui(mode)
        self._refresh_vault_and_pie()

    def _on_sort(self, key):
        if self.sort_by == key:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_by, self.sort_desc = key, False
        self.table_panel.update_headings(self.sort_by, self.sort_desc)
        self._refresh_table()

    def _on_star_change(self, tx_id, stars):
        res = self.app.tx_repo.update_stars(tx_id, stars)
        if not res.success:
            messagebox.showwarning("提示", res.message)
            return
        for tx in self.all_txs:
            if int(tx["tx_id"]) == tx_id:
                tx["necessity_stars"] = stars
                tx["is_leakage"] = (
                    tx.get("cycle_unit") is not None and int(tx.get("is_active", 1)) == 1
                    and float(tx.get("amount", 0)) < 0 and stars <= 2
                )
                if self.sort_by == "necessity_stars":
                    self._refresh_table()
                else:
                    self.table_panel.apply_star_inplace(tx_id, stars, tx.get("is_urgent"), tx.get("is_leakage"))
                break

    def _on_add(self, form):
        if not form["title"]:
            messagebox.showwarning("提示", "請輸入項目名稱")
            return
        try:
            amount = float(form["amount_raw"])
        except ValueError:
            messagebox.showwarning("提示", "金額必須是數字")
            return
        cat_name = form["category_name"]
        if not cat_name:
            messagebox.showwarning("提示", "請選擇或輸入分類")
            return
        cat_res = self.app.cat_repo.add_category(self.user_id, cat_name)
        if not cat_res.success:
            messagebox.showerror("錯誤", cat_res.message)
            return
        res = self.app.tx_repo.add_transaction(
            user_id=self.user_id, title=form["title"], amount=amount,
            category_id=cat_res.data, cycle_unit=CYCLE_LABELS.get(form["cycle_label"]),
            cycle_interval=1, start_date=form["start_date"], necessity_stars=5,
        )
        if not res.success:
            messagebox.showerror("錯誤", res.message)
            return
        self.form_panel.clear_inputs()
        self._load_data()

    def _get_selected_tx(self):
        tx_id = self.table_panel.get_selected_tx_id()
        if tx_id is None:
            messagebox.showinfo("提示", "請先選取一筆項目")
            return None
        return next((t for t in self.all_txs if int(t["tx_id"]) == tx_id), None)

    def _on_delete(self):
        tx = self._get_selected_tx()
        if not tx:
            return
        if not messagebox.askokcancel("確認刪除", f"確定永久刪除「{tx['title']}」？\n刪除後無法復原。"):
            return
        self.app.tx_repo.delete_transaction(int(tx["tx_id"]))
        self._load_data()

    def _on_toggle(self):
        tx = self._get_selected_tx()
        if not tx:
            return
        res = self.app.tx_repo.toggle_subscription(int(tx["tx_id"]))
        if not res.success:
            messagebox.showwarning("提示", res.message)
            return
        self._load_data()

    def _on_add_category(self, raw_name):
        name = (raw_name or "").strip()
        if not name:
            messagebox.showwarning("提示", "分類名稱不可為空")
            return
        res = self.app.cat_repo.add_category(self.user_id, name)
        if res.success:
            self._refresh_categories()
            self.form_panel.category_var.set(name)
        else:
            messagebox.showerror("錯誤", res.message)

    def _on_delete_category(self, raw_name):
        name = (raw_name or "").strip()
        if not name:
            messagebox.showwarning("提示", "請先選擇要刪除的分類")
            return
        cats = self.app.cat_repo.get_user_categories(self.user_id)
        target = next((c for c in cats if c["name"] == name), None)
        if not target:
            messagebox.showwarning("提示", f"找不到分類「{name}」")
            return
        if not messagebox.askokcancel("確認刪除分類",
                                      f"確定刪除分類「{name}」？\n使用此分類的帳目會保留並改為「未分類」。"):
            return
        self.app.cat_repo.delete_category(self.user_id, target["category_id"])
        self._load_data()

    # --- 小標題：資料刷新 ---
    def _refresh_categories(self):
        self.form_panel.refresh_categories(self.app.cat_repo.get_user_categories(self.user_id))

    def _refresh_table(self):
        display = (TreeSorter.sort_transactions(self.all_txs, self.sort_by, self.sort_desc)
                   if self.sort_by else self.all_txs)
        self.table_panel.render(display)

    def _refresh_vault_and_pie(self):
        raw = self.app.tx_repo.get_user_transactions(self.user_id)
        vault = self.app.user_repo.get_user_vault(self.user_id)
        text, _ = self.engine.calculate_projection(vault, raw, period=self.current_period)
        self.vault_pie.update_vault_text(text)
        totals = self.engine.get_category_totals(self.all_txs, period=self.current_period)
        self.vault_pie.draw_pie(totals.get(self.pie_mode, []), self.pie_mode)

    def _load_data(self):
        raw = self.app.tx_repo.get_user_transactions(self.user_id)
        self.all_txs = analyze_alerts(raw)
        self._refresh_categories()
        self.table_panel.update_headings(self.sort_by, self.sort_desc)
        self._refresh_table()
        self._refresh_vault_and_pie()