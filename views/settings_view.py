"""
Settings screen: business profile, theme, backup/restore and user management
(Admin only). Tabbed for clarity.
"""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from controllers.auth_controller import AuthController, Session
from utils.backup import create_backup, list_backups, restore_backup
from utils.helpers import all_settings, set_setting
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog, FormDialog
from views.components.widgets import (
    Card, DataTable, SectionTitle, ghost_button, primary_button, toast,
)

BUSINESS_FIELDS = [
    ("business_name", "Business Name"), ("address", "Address"),
    ("phone", "Phone"), ("email", "Email"), ("gst_number", "GST / Tax Number"),
    ("currency", "Currency Symbol"), ("tax_rate", "Default Tax %"),
    ("invoice_footer", "Invoice Footer"), ("session_timeout_min", "Session Timeout (min)"),
    ("low_stock_threshold", "Low Stock Threshold"),
]


class SettingsView(ctk.CTkScrollableFrame):
    def __init__(self, master, on_theme_change=None):
        super().__init__(master, fg_color="transparent")
        self.on_theme_change = on_theme_change
        self.entries: dict = {}
        self.grid_columnconfigure(0, weight=1)
        self._build()

    def _build(self):
        # business profile
        biz = Card(self)
        biz.pack(fill="x", pady=(0, 14))
        SectionTitle(biz, "🏢 Business Profile").pack(anchor="w", padx=18,
                                                      pady=(16, 8))
        grid = ctk.CTkFrame(biz, fg_color="transparent")
        grid.pack(fill="x", padx=18, pady=(0, 12))
        grid.grid_columnconfigure((1, 3), weight=1)
        for i, (key, label) in enumerate(BUSINESS_FIELDS):
            r, c = divmod(i, 2)
            ctk.CTkLabel(grid, text=label, text_color=Theme.c("text_muted"),
                         font=("Segoe UI", 12)).grid(
                row=r, column=c * 2, sticky="w", padx=(0, 8), pady=6)
            e = ctk.CTkEntry(grid, height=36, corner_radius=10, width=240)
            e.grid(row=r, column=c * 2 + 1, sticky="ew", padx=(0, 18), pady=6)
            self.entries[key] = e
        primary_button(biz, "Save Profile", self._save_profile, width=150).pack(
            anchor="e", padx=18, pady=(0, 16))

        # appearance
        appear = Card(self)
        appear.pack(fill="x", pady=(0, 14))
        SectionTitle(appear, "🎨 Appearance").pack(anchor="w", padx=18,
                                                   pady=(16, 8))
        row = ctk.CTkFrame(appear, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))
        ctk.CTkLabel(row, text="Theme", text_color=Theme.c("text_muted")).pack(
            side="left", padx=(0, 10))
        self.theme_menu = ctk.CTkOptionMenu(
            row, values=["dark", "light"], command=self._set_theme,
            fg_color=Theme.c("surface_alt"), button_color=Theme.c("primary"))
        self.theme_menu.set(Theme.mode)
        self.theme_menu.pack(side="left")

        # backup
        backup = Card(self)
        backup.pack(fill="x", pady=(0, 14))
        SectionTitle(backup, "💾 Backup & Restore").pack(anchor="w", padx=18,
                                                         pady=(16, 8))
        brow = ctk.CTkFrame(backup, fg_color="transparent")
        brow.pack(fill="x", padx=18, pady=(0, 8))
        primary_button(brow, "Backup Now", self._backup, width=140).pack(
            side="left", padx=(0, 8))
        ghost_button(brow, "Restore…", self._restore, width=140).pack(side="left")
        self.backup_lbl = ctk.CTkLabel(backup, text="",
                                       text_color=Theme.c("text_muted"),
                                       font=("Segoe UI", 11))
        self.backup_lbl.pack(anchor="w", padx=18, pady=(0, 14))

        # user management (admin only)
        if Session.can("users"):
            self._build_users()

    def _build_users(self):
        users = Card(self)
        users.pack(fill="both", expand=True, pady=(0, 14))
        head = ctk.CTkFrame(users, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 8))
        SectionTitle(head, "👥 User Management").pack(side="left")
        primary_button(head, "＋ Add User", self._add_user, width=120).pack(
            side="right")
        self.user_table = DataTable(
            users, [("Username", 130), ("Name", 160), ("Role", 100),
                    ("Active", 80), ("Last Login", 140)],
            on_row_click=self._user_actions, height=240)
        self.user_table.pack(fill="both", expand=True, padx=12, pady=(0, 14))

    # ----- handlers ------------------------------------------------------- #
    def refresh(self):
        data = all_settings()
        for key, entry in self.entries.items():
            entry.delete(0, "end")
            entry.insert(0, data.get(key, ""))
        backups = list_backups()
        self.backup_lbl.configure(
            text=f"{len(backups)} backups · latest: "
                 f"{backups[0].name if backups else 'none'}")
        if Session.can("users") and hasattr(self, "user_table"):
            self._load_users()

    def _load_users(self):
        rows = AuthController.list_users()
        self.user_table.set_rows(
            [[u["username"], u["full_name"], u["role"],
              "Yes" if u["active"] else "No", u["last_login"]] for u in rows],
            [u["id"] for u in rows])

    def _save_profile(self):
        for key, entry in self.entries.items():
            set_setting(key, entry.get())
        toast(self, "Settings saved.", "success")
        AuthController.log("settings_update", "Business profile updated")

    def _set_theme(self, mode):
        Theme.apply(mode)
        set_setting("theme", mode)
        if self.on_theme_change:
            self.on_theme_change()

    def _backup(self):
        try:
            path = create_backup()
            self.refresh()
            toast(self, f"Backup created: {path.name}", "success")
        except Exception as exc:
            toast(self, f"Backup failed: {exc}", "error")

    def _restore(self):
        path = filedialog.askopenfilename(
            title="Select backup", filetypes=[("DB backup", "*.db")])
        if not path:
            return
        ConfirmDialog(
            self, "Restore database",
            "This overwrites current data. Restart the app afterwards. Continue?",
            lambda: self._do_restore(path))

    def _do_restore(self, path):
        if restore_backup(path):
            toast(self, "Restored. Please restart the app.", "success")
        else:
            toast(self, "Restore failed.", "error")

    # ----- user management ------------------------------------------------ #
    def _add_user(self):
        def submit(d):
            if not d.get("password"):
                return False, "Password required."
            ok, msg = AuthController.create_user(
                d.get("username", ""), d.get("full_name", ""),
                d.get("password"), d.get("role", "Cashier"), d.get("email", ""))
            if ok:
                self._load_users()
                toast(self, msg, "success")
            return ok, msg

        FormDialog(self, "Add User", [
            {"key": "username", "label": "Username *", "value": ""},
            {"key": "full_name", "label": "Full Name *", "value": ""},
            {"key": "password", "label": "Password *", "value": ""},
            {"key": "role", "label": "Role", "type": "combo",
             "values": ["Admin", "Manager", "Cashier"], "value": "Cashier"},
            {"key": "email", "label": "Email", "value": ""},
        ], submit)

    def _user_actions(self, user_id: int):
        win = ctk.CTkToplevel(self)
        win.title("User Actions")
        win.geometry("320x220")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()
        ctk.CTkLabel(win, text="User Actions", font=("Segoe UI Semibold", 16),
                     text_color=Theme.c("text")).pack(pady=(18, 12))

        def reset_pw():
            win.destroy()
            FormDialog(self, "Reset Password",
                       [{"key": "pw", "label": "New Password *", "value": ""}],
                       lambda d: self._do_reset(user_id, d.get("pw", "")))

        primary_button(win, "Reset Password", reset_pw, width=200).pack(pady=6)
        ghost_button(win, "Activate", lambda: self._toggle(user_id, True, win),
                     width=200).pack(pady=6)
        ghost_button(win, "Deactivate", lambda: self._toggle(user_id, False, win),
                     width=200).pack(pady=6)

    def _do_reset(self, uid, pw):
        if not pw:
            return False, "Password required."
        ok, msg = AuthController.reset_password(uid, pw)
        toast(self, msg, "success" if ok else "error")
        return ok, msg

    def _toggle(self, uid, active, win):
        AuthController.set_active(uid, active)
        self._load_users()
        win.destroy()
        toast(self, f"User {'activated' if active else 'deactivated'}.", "success")
