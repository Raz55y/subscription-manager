import tkinter as tk       # 匯入 Tkinter 基礎 GUI 套件
from tkinter import ttk  # 匯入現代化元件庫 ttk

import matplotlib
matplotlib.use("TkAgg")  # 指定使用 TkAgg 後端，讓圖表能直接嵌入 Tkinter 視窗
matplotlib.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "SimHei", "Arial Unicode MS"]  # 設定中文字型防止亂碼
matplotlib.rcParams["axes.unicode_minus"] = False  # 修正設定中文字型後的負號顯示異常

from matplotlib.figure import Figure  # 匯入物件導向畫布容器（避免使用 pyplot 造成記憶體洩漏）
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # 匯入將 Figure 轉為 Tkinter 元件的橋接器


# 統計區間按鈕的中文標籤與內部代碼對照表
PERIOD_BUTTONS = {
    "日": "DAY",
    "週": "WEEK",
    "月": "MONTH",
    "年": "YEAR",
}

# 過去區間單次記帳淨額的標題文字對照表
PAST_LABELS = {
    "DAY": "本日已記帳單次",
    "WEEK": "過去1週已記帳單次",
    "MONTH": "過去1月已記帳單次",
    "YEAR": "過去1年已記帳單次",
}

# 未來區間預估訂閱支出的標題文字對照表
FUTURE_LABELS = {
    "DAY": "本日預估訂閱",
    "WEEK": "未來1週預估訂閱",
    "MONTH": "未來1月預估訂閱",
    "YEAR": "未來1年預估訂閱",
}


# 右下角統計與圖表面板：顯示帳面餘額、統計區間切換與互動式收支圓餅圖
class VaultPiePanel(ttk.Frame):
    def __init__(self, parent, on_period_change, on_pie_mode_change):
        super().__init__(parent)
        self.on_period_change = on_period_change      # 保存切換統計區間（日/週/月/年）的回呼函式
        self.on_pie_mode_change = on_pie_mode_change  # 保存切換支出/收入圓餅圖的回呼函式
        self.period = "MONTH"                         # 目前統計區間狀態
        self.mode = "expense"                         # 目前圓餅圖收支模式狀態
        self._slices = []                             # 保存各扇形切片物件與數值，供滑鼠懸停偵測使用
        self._summary_text = ""                       # 保存未懸停時的預設總覽文字

        # 上方三行關鍵財務摘要標籤（帳面餘額、過去單次淨額、未來預估訂閱）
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

        # 統計區間按鈕列（日 / 週 / 月 / 年）
        period_row = ttk.Frame(self)
        period_row.pack(anchor="w", padx=6, pady=2)
        ttk.Label(period_row, text="統計區間：").pack(side="left")
        self.period_buttons = {}
        for label, key in PERIOD_BUTTONS.items():
            btn = ttk.Button(
                period_row,
                text=label,
                width=4,
                command=lambda k=key: self.on_period_change(k),  # 鎖定當下迴圈的區間代碼
            )
            btn.pack(side="left", padx=2)
            self.period_buttons[key] = btn

        # 建立 Matplotlib 圓餅圖畫布並關閉座標軸邊框
        self.pie_fig = Figure(figsize=(2.6, 2.0), dpi=100)
        self.pie_ax = self.pie_fig.add_subplot(111)
        self.pie_ax.axis("off")
        self.pie_fig.subplots_adjust(left=0.03, right=0.97, top=0.97, bottom=0.03)

        # 將 Matplotlib 畫布嵌入 Tkinter 並綁定滑鼠移動與點擊偵測事件
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, master=self)
        self.pie_widget = self.pie_canvas.get_tk_widget()
        self.pie_widget.configure(height=200, highlightthickness=0)
        self.pie_widget.pack(fill="x", padx=4, pady=4)
        self.pie_canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.pie_canvas.mpl_connect("button_press_event", self._on_hover)

        # 圓餅圖下方「支出 / 收入」模式切換按鈕列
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

        # 最底部動態文字提示標籤（顯示總覽或滑鼠指到的分類明細）
        self.hover_label = ttk.Label(
            self, text="", font=("Microsoft JhengHei", 9), wraplength=310
        )
        self.hover_label.pack(anchor="w", padx=6, pady=(4, 8))

        self.set_period("MONTH")
        self.set_mode("expense")

    # 更新區間按鈕外觀：在目前選中的按鈕文字前加上「● 」標記
    def set_period(self, period):
        self.period = period
        for key, btn in self.period_buttons.items():
            btn.config(text=("● " if key == period else "") + {
                "DAY": "日",
                "WEEK": "週",
                "MONTH": "月",
                "YEAR": "年",
            }[key])

    # 更新支出/收入按鈕外觀：在目前選中的模式前加上「● 」標記
    def set_mode(self, mode):
        self.mode = mode
        self.expense_btn.config(text="● 支出" if mode == "expense" else "支出")
        self.income_btn.config(text="● 收入" if mode == "income" else "收入")

    # 更新上方三行金額文字與千分位格式
    def update_summary(self, balance, recorded_net, subscription_net):
        past_title = PAST_LABELS.get(self.period, "已記帳單次")
        future_title = FUTURE_LABELS.get(self.period, "預估訂閱")
        self.balance_label.config(text=f"帳面餘額（含預約單次） {int(balance):,}")
        self.recorded_label.config(text=f"{past_title} {int(recorded_net):,}")
        self.subscription_label.config(text=f"{future_title} {int(subscription_net):,}")

    # 依據傳入的分類資料重畫圓餅圖，並更新預設總覽文字
    def draw_pie(self, items, mode):
        self.pie_ax.clear()
        self.pie_ax.axis("off")
        self._slices = []
        mode_text = "支出" if mode == "expense" else "收入"
        suffix = "（含訂閱預估）"

        # 若無資料則在畫布中央顯示提示文字並提早結束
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

        # 從 12 點鐘方向順時針繪製圓餅圖，僅在佔比 >= 8% 的切片上顯示百分比避免重疊
        wedges, _, _ = self.pie_ax.pie(
            sizes,
            colors=colors,
            startangle=90,
            counterclock=False,
            autopct=lambda p: f"{p:.0f}%" if p >= 8 else "",
            pctdistance=0.68,
            textprops={"fontsize": 8, "color": "#1A1A1A", "fontweight": "bold"},
        )
        self.pie_ax.set_aspect("equal")  # 鎖定長寬比 1:1 確保為正圓形

        # 保存每個扇形物件與精確比例，供滑鼠懸停互動使用
        for wedge, label, size in zip(wedges, labels, sizes):
            self._slices.append((wedge, label, size, size / total * 100))

        # 組裝底部總覽文字（超過 3 個分類時簡化顯示前 3 項）
        parts = [f"{label} {size:,.0f} ({pct:.0f}%)" for _, label, size, pct in self._slices]
        if len(parts) > 3:
            detail = " / ".join(parts[:3]) + f" 等 {len(parts)} 項"
        else:
            detail = " / ".join(parts)

        self._summary_text = f"【{mode_text}{suffix}】總計 {total:,.0f}｜{detail}"
        self.hover_label.config(text=self._summary_text)
        self.pie_canvas.draw()

    # 滑鼠移動或點擊圓餅圖時，偵測游標所在的扇形並即時顯示該分類金額與比例
    def _on_hover(self, event):
        text = self._summary_text
        if event.inaxes == self.pie_ax:
            for wedge, label, size, pct in self._slices:
                if wedge.contains(event)[0]:  # 判斷滑鼠座標是否落在該扇形多邊形內
                    text = f"{label}：{size:,.0f} ({pct:.1f}%)"
        self.hover_label.config(text=text)