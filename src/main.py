# ==============================================================================
# 【大標題 1】程式總開關與組裝入口
# ------------------------------------------------------------------------------
# 作用：建立 Tk 視窗、初始化 DB 與三個 Repository、切換登入／主畫面。
# 邊界（允許）：組裝與畫面切換。
# 邊界（嚴禁）：不可寫 SQL、不可寫推演演算法、不可放大段 UI 細節。
# ==============================================================================
import tkinter as tk
from tkinter import ttk

from db.connection import DatabaseManager
from db.user_repo import UserRepository
from db.category_repo import CategoryRepository
from db.transaction_repo import TransactionRepository
from db.seed import seed_demo_data
from ui.login_view import LoginFrame
from ui.dashboard_view import DashboardFrame


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("多用戶個人記帳與週期訂閱管理系統")
        self.resizable(True, True)
        self.minsize(900, 540)

        w, h = 1180, 720
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 3)
        self.geometry(f"{w}x{h}+{x}+{y}")

        # 針對行：套用 ttk 樣式，星級點擊量測更穩定
        ttk.Style().configure("Treeview", font=("Microsoft JhengHei", 10), rowheight=26)

        self.db_mgr = DatabaseManager()
        self.user_repo = UserRepository(self.db_mgr.conn)
        self.cat_repo = CategoryRepository(self.db_mgr.conn)
        self.tx_repo = TransactionRepository(self.db_mgr.conn)
        seed_demo_data(self.db_mgr.conn, self.user_repo, self.cat_repo, self.tx_repo)

        self.current_frame = None
        self.show_login()

    def show_login(self):
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = LoginFrame(self, self)
        self.current_frame.pack(fill="both", expand=True)

    def show_dashboard(self, user):
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = DashboardFrame(self, self, user)
        self.current_frame.pack(fill="both", expand=True)

    def on_close(self):
        try:
            self.db_mgr.close()
        finally:
            self.destroy()


if __name__ == "__main__":
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()