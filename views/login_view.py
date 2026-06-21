"""
Login screen — a modern split layout: branded panel on the left, form on right.
"""
from __future__ import annotations

import customtkinter as ctk

from config.settings import APP_NAME, APP_VERSION
from controllers.auth_controller import AuthController
from utils.theme import Theme
from views.components.widgets import primary_button, toast


class LoginView(ctk.CTkFrame):
    def __init__(self, master, on_success):
        super().__init__(master, fg_color=Theme.c("bg"))
        self.on_success = on_success
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_brand()
        self._build_form()

    # ----- left brand panel ----------------------------------------------- #
    def _build_brand(self):
        panel = ctk.CTkFrame(self, fg_color=Theme.c("primary"), corner_radius=0)
        panel.grid(row=0, column=0, sticky="nsew")
        inner = ctk.CTkFrame(panel, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(inner, text="🛒", font=("Segoe UI Emoji", 76),
                     text_color="#ffffff").pack(pady=(0, 10))
        ctk.CTkLabel(inner, text=APP_NAME, font=("Segoe UI Semibold", 40),
                     text_color="#ffffff").pack()
        ctk.CTkLabel(inner, text="Modern Point of Sale", font=("Segoe UI", 16),
                     text_color="#dbe4ff").pack(pady=(2, 26))
        for feat in ("Fast checkout & barcode scan", "Inventory & suppliers",
                     "Reports, analytics & receipts"):
            ctk.CTkLabel(inner, text=f"✓  {feat}", font=("Segoe UI", 13),
                         text_color="#eaf0ff").pack(anchor="w", pady=3)

    # ----- right form panel ----------------------------------------------- #
    def _build_form(self):
        panel = ctk.CTkFrame(self, fg_color=Theme.c("bg"), corner_radius=0)
        panel.grid(row=0, column=1, sticky="nsew")
        card = ctk.CTkFrame(panel, fg_color=Theme.c("surface"), corner_radius=20,
                            border_width=1, border_color=Theme.c("border"),
                            width=380)
        card.place(relx=0.5, rely=0.5, anchor="center")

        pad = ctk.CTkFrame(card, fg_color="transparent")
        pad.pack(padx=40, pady=40, fill="both")

        ctk.CTkLabel(pad, text="Welcome back 👋",
                     font=("Segoe UI Semibold", 24),
                     text_color=Theme.c("text")).pack(anchor="w")
        ctk.CTkLabel(pad, text="Sign in to your account",
                     font=("Segoe UI", 13),
                     text_color=Theme.c("text_muted")).pack(anchor="w", pady=(2, 22))

        ctk.CTkLabel(pad, text="Username", font=("Segoe UI", 12),
                     text_color=Theme.c("text_muted")).pack(anchor="w")
        self.user_entry = ctk.CTkEntry(pad, height=42, corner_radius=10,
                                       placeholder_text="admin")
        self.user_entry.pack(fill="x", pady=(4, 14))

        ctk.CTkLabel(pad, text="Password", font=("Segoe UI", 12),
                     text_color=Theme.c("text_muted")).pack(anchor="w")
        self.pass_entry = ctk.CTkEntry(pad, height=42, corner_radius=10,
                                       show="•", placeholder_text="••••••••")
        self.pass_entry.pack(fill="x", pady=(4, 6))

        self.show_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(pad, text="Show password", variable=self.show_var,
                        command=self._toggle_pw, font=("Segoe UI", 11),
                        checkbox_width=18, checkbox_height=18).pack(
            anchor="w", pady=(0, 16))

        primary_button(pad, "Sign In", self._attempt_login, width=300).pack(
            fill="x")

        hint = ("Demo: admin/admin123 · manager/manager123 · cashier/cashier123")
        ctk.CTkLabel(pad, text=hint, font=("Segoe UI", 10),
                     text_color=Theme.c("text_muted"), wraplength=300).pack(
            pady=(18, 0))
        ctk.CTkLabel(pad, text=f"v{APP_VERSION}", font=("Segoe UI", 9),
                     text_color=Theme.c("text_muted")).pack(pady=(10, 0))

        self.user_entry.focus()
        self.pass_entry.bind("<Return>", lambda e: self._attempt_login())
        self.user_entry.bind("<Return>", lambda e: self.pass_entry.focus())

    def _toggle_pw(self):
        self.pass_entry.configure(show="" if self.show_var.get() else "•")

    def _attempt_login(self):
        ok, message = AuthController.authenticate(
            self.user_entry.get(), self.pass_entry.get())
        if ok:
            self.on_success()
        else:
            toast(self, message, "error")
            self.pass_entry.delete(0, "end")
