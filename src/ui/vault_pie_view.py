# ==============================================================================
# 【大標題 1】右下金庫與圓餅圖積木
# ------------------------------------------------------------------------------
# 作用：金庫一行文字、日/週/月/年切換、小圓餅圖、支出/收入切換與懸停明細。
# 邊界（允許）：只畫傳入資料；回呼通知 Dashboard 切換週期或模式。
# 邊界（嚴禁）：不可寫 SQL、不可自己算推演次數。
# ==============================================================================
import math
import tkinter as tk
from tkinter import ttk
import matplotlib
matplotlib.use("TkAgg")
matplotlib.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "SimHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from ui.constants import FONT_FAMILY


class VaultPiePanel(ttk.Frame):
    def __init__(self, parent, on_period_change, on_pie_mode_change):
        super().__init__(parent)
        self.on_period_change, self.on_pie_mode_change = on_period_change, on_pie_mode_change
        self._pie_slices, self._pie_summary = [], ""

        self.vault_label = ttk.Label(self, text="金庫 0 (0)", font=(FONT_FAMILY, 14, "bold"))
        self.vault_label.pack(anchor="w", padx=6, pady=(4, 2))

        period_frame = ttk.Frame(self)
        period_frame.pack(anchor="w", padx=6, pady=2)
        ttk.Label(period_frame, text="推演：").pack(side="left")
        for label in ("日", "週", "月", "年"):
            ttk.Button(period_frame, text=label, width=4,
                       command=lambda l=label: self.on_period_change(l)).pack(side="left", padx=2)

        self.pie_fig = Figure(figsize=(2.6, 2.0), dpi=100)
        self.pie_ax = self.pie_fig.add_subplot(111)
        self.pie_ax.axis("off")
        self.pie_fig.subplots_adjust(left=0.03, right=0.97, top=0.97, bottom=0.03)
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, master=self)
        self.pie_widget = self.pie_canvas.get_tk_widget()
        self.pie_widget.configure(height=200, highlightthickness=0)
        self.pie_widget.pack(fill="x", padx=4, pady=4)
        self.pie_widget.bind("<Configure>", self._on_resize)
        self.pie_canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.pie_canvas.mpl_connect("button_press_event", self._on_hover)

        toggle = ttk.Frame(self)
        toggle.pack(pady=2)
        self.btn_expense = ttk.Button(toggle, text="● 支出", width=8,
                                      command=lambda: self.on_pie_mode_change("expense"))
        self.btn_expense.pack(side="left", padx=2)
        self.btn_income = ttk.Button(toggle, text="收入", width=8,
                                     command=lambda: self.on_pie_mode_change("income"))
        self.btn_income.pack(side="left", padx=2)

        self.hover_label = ttk.Label(self, text="", font=(FONT_FAMILY, 9), wraplength=310)
        self.hover_label.pack(anchor="w", padx=6, pady=(4, 8))

    def update_vault_text(self, text):
        self.vault_label.config(text=text)

    def set_mode_ui(self, mode):
        self.btn_expense.config(text="● 支出" if mode == "expense" else "支出")
        self.btn_income.config(text="● 收入" if mode == "income" else "收入")

    def _on_resize(self, event):
        w, h = max(120, event.width), max(110, event.height)
        cw, ch = self.pie_fig.get_size_inches()
        tw, th = w / self.pie_fig.dpi, h / self.pie_fig.dpi
        if abs(cw - tw) < 0.02 and abs(ch - th) < 0.02:
            return
        self.pie_fig.set_size_inches(tw, th, forward=False)
        self.pie_fig.subplots_adjust(left=0.03, right=0.97, top=0.97, bottom=0.03)
        self.pie_canvas.draw_idle()

    def draw_pie(self, items, mode):
        self.pie_ax.clear()
        self.pie_ax.axis("off")
        self._pie_slices, self._pie_summary = [], ""
        mode_text = "支出" if mode == "expense" else "收入"

        if not items:
            self.pie_ax.text(0.5, 0.5, "尚無資料", ha="center", va="center", fontsize=10)
            self.pie_canvas.draw()
            self.hover_label.config(text=f"【{mode_text}】尚無資料")
            return

        labels = [it["label"] for it in items]
        sizes = [it["amount"] for it in items]
        colors = [it["color"] for it in items]
        total = sum(sizes)
        if total <= 0:
            self.pie_ax.text(0.5, 0.5, "尚無資料", ha="center", va="center", fontsize=10)
            self.pie_canvas.draw()
            self.hover_label.config(text=f"【{mode_text}】尚無資料")
            return

        wedges, _, _ = self.pie_ax.pie(
            sizes, colors=colors, startangle=90, counterclock=False,
            autopct=lambda p: f"{p:.0f}%" if p >= 8 else "", pctdistance=0.68,
            textprops={"fontsize": 8, "color": "#1A1A1A", "fontweight": "bold"},
        )
        self.pie_ax.set_aspect("equal")
        for w, label, size in zip(wedges, labels, sizes):
            self._pie_slices.append((label, size, size / total * 100))

        parts = [f"{l} {s:,.0f} ({p:.0f}%)" for l, s, p in self._pie_slices]
        self._pie_summary = (
            f"【{mode_text}】總計 {total:,.0f}｜" +
            (" / ".join(parts[:3]) + f" 等 {len(parts)} 項" if len(parts) > 3 else " / ".join(parts))
        )
        self.hover_label.config(text=self._pie_summary)
        self.pie_canvas.draw()

    def _on_hover(self, event):
        if event.inaxes != self.pie_ax or event.xdata is None or event.ydata is None or not self._pie_slices:
            self.hover_label.config(text=self._pie_summary)
            return
        dx, dy = float(event.xdata), float(event.ydata)
        if math.hypot(dx, dy) > 1.0:
            self.hover_label.config(text=self._pie_summary)
            return
        ang = math.degrees(math.atan2(dy, dx))
        cw = (90.0 - ang) % 360.0
        total = sum(s for _, s, _ in self._pie_slices)
        if total <= 0:
            return
        cum = 0.0
        for label, size, pct in self._pie_slices:
            frac = size / total * 360.0
            if cum <= cw < cum + frac:
                self.hover_label.config(text=f"{label}：{size:,.0f} ({pct:.1f}%)")
                return
            cum += frac
        self.hover_label.config(text=self._pie_summary)