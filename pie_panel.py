import tkinter as tk
from tkinter import ttk

import matplotlib
matplotlib.use("TkAgg")
matplotlib.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "SimHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


PERIOD_BUTTONS = {
    "日": "DAY",
    "週": "WEEK",
    "月": "MONTH",
    "年": "YEAR",
}

PAST_LABELS = {
    "DAY": "本日已記帳單次",
    "WEEK": "過去1週已記帳單次",
    "MONTH": "過去1月已記帳單次",
    "YEAR": "過去1年已記帳單次",
}

FUTURE_LABELS = {
    "DAY": "本日預估訂閱",
    "WEEK": "未來1週預估訂閱",
    "MONTH": "未來1月預估訂閱",
    "YEAR": "未來1年預估訂閱",
}


class VaultPiePanel(ttk.Frame):
    def __init__(self, parent, on_period_change, on_pie_mode_change):
        super().__init__(parent)
        self.on_period_change = on_period_change
        self.on_pie_mode_change = on_pie_mode_change
        self.period = "MONTH"
        self.mode = "expense"
        self._slices = []
        self._summary_text = ""

        self.balance_label = ttk.Label(
            self, text="帳面餘額（含預約單次） 0", font=("Microsoft JhengHei", 13, "bold")
        )
        self.balance_label.pack(anchor="w", padx=6, pady=(4, 2))

        self.recorded_label = ttk.Label(
            self, text="過去1月已記帳單次 0", font=("Microsoft JhengHei", 10)
        )
        self.recorded_label.pack(anchor="w", padx=6)

        self.subscription_label = ttk.Label(
            self, text="未來1月預估訂閱 0", font=("Microsoft JhengHei", 10)
        )
        self.subscription_label.pack(anchor="w", padx=6, pady=(0, 4))

        period_row = ttk.Frame(self)
        period_row.pack(anchor="w", padx=6, pady=2)
        ttk.Label(period_row, text="統計區間：").pack(side="left")
        self.period_buttons = {}
        for label, key in PERIOD_BUTTONS.items():
            btn = ttk.Button(
                period_row,
                text=label,
                width=4,
                command=lambda k=key: self.on_period_change(k),
            )
            btn.pack(side="left", padx=2)
            self.period_buttons[key] = btn

        self.pie_fig = Figure(figsize=(2.6, 2.0), dpi=100)
        self.pie_ax = self.pie_fig.add_subplot(111)
        self.pie_ax.axis("off")
        self.pie_fig.subplots_adjust(left=0.03, right=0.97, top=0.97, bottom=0.03)

        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, master=self)
        self.pie_widget = self.pie_canvas.get_tk_widget()
        self.pie_widget.configure(height=200, highlightthickness=0)
        self.pie_widget.pack(fill="x", padx=4, pady=4)
        self.pie_canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.pie_canvas.mpl_connect("button_press_event", self._on_hover)

        mode_row = ttk.Frame(self)
        mode_row.pack(pady=2)
        self.expense_btn = ttk.Button(
            mode_row,
            text="支出",
            width=8,
            command=lambda: self.on_pie_mode_change("expense"),
        )
        self.expense_btn.pack(side="left", padx=2)
        self.income_btn = ttk.Button(
            mode_row,
            text="收入",
            width=8,
            command=lambda: self.on_pie_mode_change("income"),
        )
        self.income_btn.pack(side="left", padx=2)

        self.hover_label = ttk.Label(
            self, text="", font=("Microsoft JhengHei", 9), wraplength=310
        )
        self.hover_label.pack(anchor="w", padx=6, pady=(4, 8))

        self.set_period("MONTH")
        self.set_mode("expense")

    def set_period(self, period):
        self.period = period
        for key, btn in self.period_buttons.items():
            btn.config(text=("● " if key == period else "") + {
                "DAY": "日",
                "WEEK": "週",
                "MONTH": "月",
                "YEAR": "年",
            }[key])

    def set_mode(self, mode):
        self.mode = mode
        self.expense_btn.config(text="● 支出" if mode == "expense" else "支出")
        self.income_btn.config(text="● 收入" if mode == "income" else "收入")

    def update_summary(self, balance, recorded_net, subscription_net):
        past_title = PAST_LABELS.get(self.period, "已記帳單次")
        future_title = FUTURE_LABELS.get(self.period, "預估訂閱")
        self.balance_label.config(text=f"帳面餘額（含預約單次） {int(balance):,}")
        self.recorded_label.config(text=f"{past_title} {int(recorded_net):,}")
        self.subscription_label.config(text=f"{future_title} {int(subscription_net):,}")

    def draw_pie(self, items, mode):
        self.pie_ax.clear()
        self.pie_ax.axis("off")
        self._slices = []
        mode_text = "支出" if mode == "expense" else "收入"
        suffix = "（含訂閱預估）"

        if not items:
            self.pie_ax.text(0.5, 0.5, "尚無資料", ha="center", va="center", fontsize=10)
            self.pie_canvas.draw()
            self._summary_text = f"【{mode_text}{suffix}】尚無資料"
            self.hover_label.config(text=self._summary_text)
            return

        labels = [item["label"] for item in items]
        sizes = [item["amount"] for item in items]
        colors = [item["color"] for item in items]
        total = sum(sizes)

        wedges, _, _ = self.pie_ax.pie(
            sizes,
            colors=colors,
            startangle=90,
            counterclock=False,
            autopct=lambda p: f"{p:.0f}%" if p >= 8 else "",
            pctdistance=0.68,
            textprops={"fontsize": 8, "color": "#1A1A1A", "fontweight": "bold"},
        )
        self.pie_ax.set_aspect("equal")

        for wedge, label, size in zip(wedges, labels, sizes):
            self._slices.append((wedge, label, size, size / total * 100))

        parts = [f"{label} {size:,.0f} ({pct:.0f}%)" for _, label, size, pct in self._slices]
        if len(parts) > 3:
            detail = " / ".join(parts[:3]) + f" 等 {len(parts)} 項"
        else:
            detail = " / ".join(parts)

        self._summary_text = f"【{mode_text}{suffix}】總計 {total:,.0f}｜{detail}"
        self.hover_label.config(text=self._summary_text)
        self.pie_canvas.draw()

    def _on_hover(self, event):
        text = self._summary_text
        if event.inaxes == self.pie_ax:
            for wedge, label, size, pct in self._slices:
                if wedge.contains(event)[0]:
                    text = f"{label}：{size:,.0f} ({pct:.1f}%)"
        self.hover_label.config(text=text)