# ==============================================================================
# 【大標題 1】登入與註冊畫面
# ------------------------------------------------------------------------------
# 作用：帳密登入、註冊彈窗、一鍵填入測試帳號。
# 邊界（允許）：呼叫 user_repo，成功通知 App 切換畫面。
# 邊界（嚴禁）：不可直接寫 SQL；不可使用 bind_all("<Return>")。
# ==============================================================================
import tkinter as tk
from tkinter import ttk, messagebox
from ui.constants import FONT_FAMILY


class LoginFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        wrapper = ttk.Frame(self)
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(wrapper, text="多用戶個人記帳與週期訂閱管理系統",
                  font=(FONT_FAMILY, 18, "bold")).pack(pady=(0, 20))

        form = ttk.Frame(wrapper)
        form.pack()
        ttk.Label(form, text="帳號：", font=(FONT_FAMILY, 12)).grid(row=0, column=0, sticky="e", pady=5)
        self.username_entry = ttk.Entry(form, width=24, font=(FONT_FAMILY, 12))
        self.username_entry.grid(row=0, column=1, pady=5)

        ttk.Label(form, text="密碼：", font=(FONT_FAMILY, 12)).grid(row=1, column=0, sticky="e", pady=5)
        self.password_entry = ttk.Entry(form, width=24, show="*", font=(FONT_FAMILY, 12))
        self.password_entry.grid(row=1, column=1, pady=5)

        btn_frame = ttk.Frame(wrapper)
        btn_frame.pack(pady=16)
        ttk.Button(btn_frame, text="登入", command=self._on_login).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="註冊新帳號", command=self._on_register).pack(side="left", padx=6)

        quick = ttk.Frame(wrapper)
        quick.pack(pady=8)
        ttk.Label(quick, text="快速測試（密碼皆為 1234）：", font=(FONT_FAMILY, 10)).pack(side="left", padx=(0, 6))
        ttk.Button(quick, text="一鍵填入 user1", command=lambda: self._quick_fill("user1")).pack(side="left", padx=4)
        ttk.Button(quick, text="一鍵填入 user2", command=lambda: self._quick_fill("user2")).pack(side="left", padx=4)

        # 針對行：只綁兩個輸入框，修掉切畫面後全域 Enter 殘留觸發 TclError 的問題
        self.username_entry.bind("<Return>", lambda e: self._on_login())
        self.password_entry.bind("<Return>", lambda e: self._on_login())
        self.username_entry.focus_set()

    def _quick_fill(self, name):
        self.username_entry.delete(0, tk.END)
        self.username_entry.insert(0, name)
        self.password_entry.delete(0, tk.END)
        self.password_entry.insert(0, "1234")

    def _on_login(self):
        res = self.app.user_repo.login_user(
            self.username_entry.get().strip(), self.password_entry.get()
        )
        if not res.success:
            messagebox.showerror("登入失敗", res.message)
            return
        # 針對行：轉成 dict 傳給 DashboardFrame，保持介面穩定
        self.app.show_dashboard({
            "user_id": res.user_id, "username": res.username,
            "initial_vault": res.initial_vault,
        })

    def _on_register(self):
        dlg = tk.Toplevel(self)
        dlg.title("註冊新帳號")
        dlg.geometry("320x220")
        dlg.transient(self)
        dlg.grab_set()

        ttk.Label(dlg, text="帳號：").pack(pady=(12, 0))
        u_entry = ttk.Entry(dlg, width=24)
        u_entry.pack()
        ttk.Label(dlg, text="密碼：").pack(pady=(8, 0))
        p_entry = ttk.Entry(dlg, width=24, show="*")
        p_entry.pack()
        ttk.Label(dlg, text="初始金庫金額：").pack(pady=(8, 0))
        v_entry = ttk.Entry(dlg, width=24)
        v_entry.insert(0, "0")
        v_entry.pack()

        def do_register():
            res = self.app.user_repo.register_user(u_entry.get(), p_entry.get(), v_entry.get())
            if not res.success:
                messagebox.showerror("註冊失敗", res.message)
                return
            # 針對行：建立預設 8 分類
            for name, color in [
                ("AI工具", "#4A90E2"), ("影音娛樂", "#E67E22"), ("飲食", "#2ECC71"),
                ("交通", "#9B59B6"), ("日常購物", "#F1C40F"), ("學習/工作", "#1ABC9C"),
                ("投資理財", "#E74C3C"), ("其他", "#95A5A6"),
            ]:
                self.app.cat_repo.add_category(res.user_id, name, color)
            messagebox.showinfo("成功", f"註冊成功！user_id = {res.user_id}，請登入")
            dlg.destroy()

        ttk.Button(dlg, text="確定註冊", command=do_register).pack(pady=12)