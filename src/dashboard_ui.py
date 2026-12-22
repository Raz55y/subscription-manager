from datetime import date
import tkinter as tk
from tkinter import ttk, messagebox

import core
import db
from form_panel import ControlFormPanel
from pie_panel import VaultPiePanel
from table_panel import TxTablePanel


class DashboardFrame(ttk.Frame):
    def __init__(self, parent, app, user):
        super().__init__(parent)
        self.app = app
        self.user = user
        self.user_id = user["user_id"]
        self.today = date.today()

        self.period = "MONTH"
        self.pie_mode = "expense"
        self.sort_key = None
        self.sort_desc = False

        self._build_topbar()
        self._build_body()
        self.refresh()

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

    def _build_body(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)

        self.table_panel = TxTablePanel(body, self._on_sort, self._on_star_change)
        self.table_panel.grid(row=0, column=0, sticky="nsew")

        right_outer = ttk.Frame(body, width=340)
        right_outer.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        right_outer.grid_propagate(False)
        right_outer.grid_rowconfigure(0, weight=1)
        right_outer.grid_columnconfigure(0, weight=1)

        background = ttk.Style().lookup("TFrame", "background") or "#f0f0f0"
        canvas = tk.Canvas(right_outer, highlightthickness=0, borderwidth=0, bg=background)
        vsb = ttk.Scrollbar(right_outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        right_inner = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=right_inner, anchor="nw")
        right_inner.bind(
            "<Configure>",
            lambda event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(window_id, width=event.width),
        )

        self.form_panel = ControlFormPanel(
            right_inner,
            self._on_add,
            self._on_delete,
            self._on_toggle,
            self._on_add_category,
            self._on_delete_category,
        )
        self.form_panel.pack(fill="x", padx=6, pady=(0, 8))

        self.pie_panel = VaultPiePanel(
            right_inner,
            self._on_period_change,
            self._on_pie_mode_change,
        )
        self.pie_panel.pack(fill="x")

    def refresh(self):
        transactions = db.list_transactions(self.app.conn, self.user_id)
        rows = core.analyze_alerts(transactions, self.today)

        if self.sort_key is not None:
            rows = core.sort_rows(rows, self.sort_key, self.sort_desc)

        self.table_panel.render(rows)

        categories = db.list_categories(self.app.conn, self.user_id)
        self.form_panel.set_categories([c["name"] for c in categories])

        balance = db.get_balance(self.app.conn, self.user_id)
        recorded_net = core.sum_net_single(transactions, self.period, self.today)
        subscription_net = core.sum_net_subscription(
            transactions, self.period, self.today
        )

        self.pie_panel.set_period(self.period)
        self.pie_panel.set_mode(self.pie_mode)
        self.pie_panel.update_summary(balance, recorded_net, subscription_net)

        totals = core.category_totals(transactions, self.period, self.today)
        items = totals["expense" if self.pie_mode == "expense" else "income"]
        self.pie_panel.draw_pie(
            items,
            self.pie_mode,
            include_subscription=(subscription_net != 0),
        )

    def _on_sort(self, column):
        if self.sort_key == column:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_key = column
            self.sort_desc = False
        self.table_panel.update_sort_indicator(self.sort_key, self.sort_desc)
        self.refresh()

    def _on_star_change(self, tx_id, new_stars):
        if db.update_stars(self.app.conn, tx_id, new_stars):
            self.refresh()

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
        self.form_panel.clear_inputs()
        self.refresh()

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

    def _on_add_category(self, name):
        _, err = db.add_category(self.app.conn, self.user_id, name)
        if err:
            messagebox.showerror("錯誤", err)
            return
        self.refresh()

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

    def _on_period_change(self, period):
        self.period = period
        self.refresh()

    def _on_pie_mode_change(self, mode):
        self.pie_mode = mode
        self.refresh()