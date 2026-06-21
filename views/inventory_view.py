"""Inventory screen: alerts (low/out/expiring), stock adjustment, movement log."""
from __future__ import annotations

import customtkinter as ctk

from controllers.inventory_controller import InventoryController
from controllers.product_controller import ProductController
from utils.helpers import safe_int
from utils.theme import Theme
from views.components.dialogs import FormDialog
from views.components.widgets import (
    Card, DataTable, SectionTitle, StatCard, primary_button, toast,
)

MOVE_COLS = [("Time", 140), ("Product", 200), ("Change", 80), ("Reason", 110),
             ("Note", 140)]


class InventoryView(ctk.CTkScrollableFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self._build()

    def _build(self):
        # alert tiles
        tiles = ctk.CTkFrame(self, fg_color="transparent")
        tiles.pack(fill="x", pady=(0, 14))
        for i in range(3):
            tiles.grid_columnconfigure(i, weight=1, uniform="t")
        self.card_low = StatCard(tiles, "Low Stock", "—", "⚠️", Theme.c("warning"))
        self.card_out = StatCard(tiles, "Out of Stock", "—", "🚫", Theme.c("danger"))
        self.card_exp = StatCard(tiles, "Expiring (30d)", "—", "⏰", "#8b5cf6")
        self.card_low.grid(row=0, column=0, padx=6, sticky="nsew")
        self.card_out.grid(row=0, column=1, padx=6, sticky="nsew")
        self.card_exp.grid(row=0, column=2, padx=6, sticky="nsew")

        action = ctk.CTkFrame(self, fg_color="transparent")
        action.pack(fill="x", pady=(0, 8))
        primary_button(action, "＋ Stock Adjustment", self._adjust,
                       width=190).pack(side="left")

        # alerts list
        alerts = Card(self)
        alerts.pack(fill="x", pady=(0, 14))
        SectionTitle(alerts, "Stock Alerts").pack(anchor="w", padx=18,
                                                  pady=(14, 6))
        self.alert_holder = ctk.CTkFrame(alerts, fg_color="transparent")
        self.alert_holder.pack(fill="x", padx=14, pady=(0, 14))

        # movements
        movecard = Card(self)
        movecard.pack(fill="both", expand=True)
        SectionTitle(movecard, "Stock Movement History").pack(
            anchor="w", padx=18, pady=(14, 6))
        self.move_table = DataTable(movecard, MOVE_COLS, height=320)
        self.move_table.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def refresh(self):
        low = InventoryController.low_stock()
        out = InventoryController.out_of_stock()
        exp = InventoryController.expiring(30)
        self.card_low.set_value(str(len(low)))
        self.card_out.set_value(str(len(out)))
        self.card_exp.set_value(str(len(exp)))

        for w in self.alert_holder.winfo_children():
            w.destroy()
        items = ([("⚠️ Low", x["name"], f"{x['stock']}/{x['min']}",
                   Theme.c("warning")) for x in low] +
                 [("⏰ Expiring", x["name"], x["expiry"], "#8b5cf6") for x in exp])
        if not items:
            ctk.CTkLabel(self.alert_holder, text="✅ Everything looks good.",
                         text_color=Theme.c("accent")).pack(pady=12)
        for tag, name, info, color in items[:30]:
            row = ctk.CTkFrame(self.alert_holder, fg_color=Theme.c("surface_alt"),
                               corner_radius=10)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=f"{tag}  {name}", text_color=Theme.c("text")).pack(
                side="left", padx=10, pady=6)
            ctk.CTkLabel(row, text=info, text_color=color,
                         font=("Segoe UI Semibold", 12)).pack(side="right",
                                                              padx=10)

        moves = InventoryController.movements(200)
        self.move_table.set_rows(
            [[m["time"], m["product"],
              f"+{m['change']}" if m["change"] > 0 else str(m["change"]),
              m["reason"], m["note"]] for m in moves])

    def _adjust(self):
        products = ProductController.list_products(page_size=500)[0]
        names = [p["name"] for p in products]
        lookup = {p["name"]: p["id"] for p in products}

        def submit(d):
            pid = lookup.get(d.get("product"))
            change = safe_int(d.get("change"))
            ok, msg = InventoryController.adjust_stock(
                pid, change, d.get("reason", "adjustment"), d.get("note", ""))
            if ok:
                self.refresh()
                toast(self, msg, "success")
            return ok, msg

        FormDialog(self, "Stock Adjustment", [
            {"key": "product", "label": "Product", "type": "combo",
             "values": names or ["(none)"], "value": names[0] if names else ""},
            {"key": "change", "label": "Change (+in / -out)", "value": "0"},
            {"key": "reason", "label": "Reason", "type": "combo",
             "values": ["adjustment", "stock_in", "stock_out", "damage", "transfer"],
             "value": "adjustment"},
            {"key": "note", "label": "Note", "value": ""},
        ], submit)
