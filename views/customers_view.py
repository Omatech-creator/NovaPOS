"""Customers screen: list, add/edit/delete, purchase history & loyalty."""
from __future__ import annotations

import customtkinter as ctk

from controllers.auth_controller import Session
from controllers.customer_controller import CustomerController
from utils.helpers import money
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog, FormDialog
from views.components.widgets import (
    DataTable, danger_button, ghost_button, primary_button, toast,
)

COLUMNS = [("Name", 180), ("Phone", 130), ("Membership", 110),
           ("Points", 80), ("Credit", 90)]


class CustomersView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(0, weight=1)
        self.search = ctk.CTkEntry(bar, height=42, corner_radius=12,
                                   placeholder_text="🔍  Search customers")
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        primary_button(bar, "＋ Add Customer", self._add, width=150).grid(
            row=0, column=1)

        self.table = DataTable(self, COLUMNS, on_row_click=self._open)
        self.table.grid(row=1, column=0, sticky="nsew", pady=(8, 0))

    def refresh(self):
        rows = CustomerController.list_customers(self.search.get())
        self.table.set_rows(
            [[c["name"], c["phone"], c["membership"], c["reward_points"],
              money(c["store_credit"])] for c in rows],
            [c["id"] for c in rows])

    def focus_search(self):
        self.search.focus()

    def _fields(self, d=None):
        d = d or {}
        return [
            {"key": "name", "label": "Name *", "value": d.get("name", "")},
            {"key": "phone", "label": "Phone", "value": d.get("phone", "")},
            {"key": "email", "label": "Email", "value": d.get("email", "")},
            {"key": "address", "label": "Address", "value": d.get("address", "")},
            {"key": "membership", "label": "Membership", "type": "combo",
             "values": ["Regular", "Silver", "Gold"],
             "value": d.get("membership", "Regular")},
            {"key": "reward_points", "label": "Reward Points",
             "value": d.get("reward_points", "0")},
            {"key": "store_credit", "label": "Store Credit",
             "value": d.get("store_credit", "0")},
        ]

    def _add(self):
        FormDialog(self, "Add Customer", self._fields(), self._save)

    def _save(self, form, cid=None):
        form["id"] = cid
        ok, msg = CustomerController.save(form)
        if ok:
            self.refresh()
            toast(self, msg, "success")
        return ok, msg

    def _open(self, cid: int):
        data = CustomerController.get(cid)
        if not data:
            return
        win = ctk.CTkToplevel(self)
        win.title(data["name"])
        win.geometry("460x520")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()

        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 6))
        ctk.CTkLabel(head, text=f"👤 {data['name']}",
                     font=("Segoe UI Semibold", 20),
                     text_color=Theme.c("text")).pack(anchor="w")
        ctk.CTkLabel(head, text=f"{data['membership']} · {data['reward_points']} pts"
                                f" · {data['phone']}",
                     text_color=Theme.c("text_muted")).pack(anchor="w")

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=18, pady=6)
        primary_button(actions, "Edit",
                       lambda: (win.destroy(),
                                FormDialog(self, "Edit Customer",
                                           self._fields(data),
                                           lambda f: self._save(f, cid))),
                       width=100).pack(side="left", padx=(0, 8))
        if Session.can("customer.delete"):
            danger_button(actions, "Delete",
                          lambda: ConfirmDialog(
                              win, "Delete customer", f"Delete {data['name']}?",
                              lambda: (self._delete(cid), win.destroy())),
                          width=100).pack(side="left")

        ctk.CTkLabel(win, text="Purchase History",
                     font=("Segoe UI Semibold", 15),
                     text_color=Theme.c("text")).pack(anchor="w", padx=18,
                                                      pady=(14, 4))
        holder = ctk.CTkScrollableFrame(win, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=12, pady=(0, 14))
        history = CustomerController.purchase_history(cid)
        if not history:
            ctk.CTkLabel(holder, text="No purchases yet.",
                         text_color=Theme.c("text_muted")).pack(pady=20)
        for h in history:
            row = ctk.CTkFrame(holder, fg_color=Theme.c("surface"),
                               corner_radius=10)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=f"{h['invoice_no']} · {h['date']}",
                         text_color=Theme.c("text")).pack(side="left", padx=10,
                                                          pady=8)
            ctk.CTkLabel(row, text=money(h["total"]),
                         text_color=Theme.c("accent"),
                         font=("Segoe UI Semibold", 12)).pack(side="right",
                                                              padx=10)

    def _delete(self, cid):
        ok, msg = CustomerController.delete(cid)
        self.refresh()
        toast(self, msg, "success" if ok else "error")
