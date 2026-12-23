import tkinter as tk
from tkinter import ttk, messagebox

import db


class LoginFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        wrapper = ttk.Frame(self)
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(
            wrapper,
            text="多用戶個人記帳與週期訂閱管理系統",
            font=("Microsoft JhengHei", 18, "bold"),
        ).pack(pady=(0, 20))

        form = ttk.Frame(wrapper)
        form.pack()

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()

        ttk.Label(form, text="帳號：", font=("Microsoft JhengHei", 12)).grid(
            row=0, column=0, sticky="e", pady=5
        )
        self.username_entry = ttk.Entry(
            form, textvariable=self.username_var, width=24, font=("Microsoft JhengHei", 12)
        )
        self.username_entry.grid(row=0, column=1, pady=5)

        ttk.Label(form, text="密碼：", font=("Microsoft JhengHei", 12)).grid(
            row=1, column=0, sticky="e", pady=5
        )
        self.password_entry = ttk.Entry(
            form,
            textvariable=self.password_var,
            width=24,
            show="*",
            font=("Microsoft JhengHei", 12),
        )
        self.password_entry.grid(row=1, column=1, pady=5)

        button_row = ttk.Frame(wrapper)
        button_row.pack(pady=16)

        ttk.Button(button_row, text="登入", command=self._on_login).pack(
            side="left", padx=6
        )
        ttk.Button(button_row, text="註冊新帳號", command=self._on_register).pack(
            side="left", padx=6
        )

        quick_row = ttk.Frame(wrapper)
        quick_row.pack(pady=8)

        ttk.Label(
            quick_row,
            text="快速測試（密碼皆為 1234）：",
            font=("Microsoft JhengHei", 10),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            quick_row,
            text="一鍵填入 user1",
            command=lambda: self._quick_fill("user1"),
        ).pack(side="left", padx=4)
        ttk.Button(
            quick_row,
            text="一鍵填入 user2",
            command=lambda: self._quick_fill("user2"),
        ).pack(side="left", padx=4)

        self.username_entry.bind("<Return>", lambda event: self._on_login())
        self.password_entry.bind("<Return>", lambda event: self._on_login())
        self.username_entry.focus_set()

    def _quick_fill(self, name):
        self.username_var.set(name)
        self.password_var.set("1234")

    def _on_login(self):
        user = db.login(
            self.app.conn,
            self.username_var.get(),
            self.password_var.get(),
        )
        if not user:
            messagebox.showerror("登入失敗", "帳號或密碼錯誤")
            return
        self.app.show_dashboard(user)

    def _on_register(self):
        dlg = tk.Toplevel(self)
        dlg.title("註冊新帳號")
        dlg.geometry("320x230")
        dlg.transient(self)
        dlg.grab_set()

        u_var = tk.StringVar()
        p_var = tk.StringVar()
        v_var = tk.StringVar(value="0")

        ttk.Label(dlg, text="帳號：").pack(pady=(12, 0))
        u_entry = ttk.Entry(dlg, textvariable=u_var, width=24)
        u_entry.pack()

        ttk.Label(dlg, text="密碼：").pack(pady=(8, 0))
        p_entry = ttk.Entry(dlg, textvariable=p_var, width=24, show="*")
        p_entry.pack()

        ttk.Label(dlg, text="初始本金：").pack(pady=(8, 0))
        v_entry = ttk.Entry(dlg, textvariable=v_var, width=24)
        v_entry.pack()

        def submit_register():
            uid, err = db.register(
                self.app.conn,
                u_var.get(),
                p_var.get(),
                v_var.get(),
            )
            if err:
                messagebox.showerror("註冊失敗", err)
                return
            messagebox.showinfo("註冊成功", "帳號已建立，請登入")
            dlg.destroy()

        ttk.Button(dlg, text="確定註冊", command=submit_register).pack(pady=12)

        u_entry.bind("<Return>", lambda event: submit_register())
        p_entry.bind("<Return>", lambda event: submit_register())
        v_entry.bind("<Return>", lambda event: submit_register())
        u_entry.focus_set()