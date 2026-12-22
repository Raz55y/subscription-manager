import tkinter as tk
from tkinter import ttk

from dashboard_ui import DashboardFrame
import db
from login_ui import LoginFrame


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("多用戶個人記帳與週期訂閱管理系統")
        self.resizable(True, True)
        self.minsize(900, 540)

        width = 1180
        height = 720
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 3)
        self.geometry(f"{width}x{height}+{x}+{y}")

        ttk.Style().configure("Treeview", font=("Microsoft JhengHei", 10), rowheight=26)

        self.conn = db.connect()
        self.current_frame = None
        self.show_login()

    def _swap_frame(self, frame):
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = frame
        self.current_frame.pack(fill="both", expand=True)

    def show_login(self):
        self._swap_frame(LoginFrame(self, self))

    def show_dashboard(self, user):
        self._swap_frame(DashboardFrame(self, self, user))

    def on_close(self):
        self.conn.close()
        self.destroy()


if __name__ == "__main__":
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()