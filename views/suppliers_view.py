"""Suppliers screen: supplier list + purchase orders (create & receive)."""
from __future__ import annotations

import customtkinter as ctk

from controllers.product_controller import ProductController
from controllers.supplier_controller import SupplierController
from utils.helpers import money, safe_float, safe_int
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog, FormDialog
from views.components.widgets import (
    DataTable, ghost_button, primary_button, toast,
)

SUP_COLS = [("Name", 180), ("Contact", 140), ("Phone", 130), ("Outstanding", 110)]
PO_COLS = [("PO #", 130), ("Supplier", 160), ("Total", 100), ("Status", 100),
           ("Date", 100)]


class SuppliersView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tabs = ctk.CTkSegmentedButton(
            self, values=["Suppliers", "Purchase Orders"],
            command=lambda _: self.refresh())
        self.tabs.set("Suppliers")
        self.tabs.grid(row=0, column=0, sticky="w", pady=(0, 8))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="e")
        primary_button(bar, "＋ Supplier", self._add_supplier, width=110).pack(
            side="left", padx=4)
        primary_button(bar, "＋ Purchase Order", self._new_po, width=160).pack(
            side="left")

        self.sup_table = DataTable(self, SUP_COLS, on_row_click=self._edit_supplier)
        self.po_table = DataTable(self, PO_COLS, on_row_click=self._open_po)

    def refresh(self):
        which = self.tabs.get()
        self.sup_table.grid_forget()
        self.po_table.grid_forget()
        if which == "Suppliers":
            self.sup_table.grid(row=1, column=0, sticky="nsew")
            rows = SupplierController.list_suppliers()
            self.sup_table.set_rows(
                [[s["name"], s["contact_person"], s["phone"],
                  money(s["outstanding_balance"])] for s in rows],
                [s["id"] for s in rows])
        else:
            self.po_table.grid(row=1, column=0, sticky="nsew")
            rows = SupplierController.list_orders()
            colors = [Theme.c("accent") if r["status"] == "received"
                      else Theme.c("warning") for r in rows]
            self.po_table.set_rows(
                [[r["po_number"], r["supplier"], money(r["total"]),
                  r["status"].title(), r["date"]] for r in rows],
                [r["id"] for r in rows], colors)

    def _sup_fields(self, d=None):
        d = d or {}
        return [
            {"key": "name", "label": "Name *", "value": d.get("name", "")},
            {"key": "contact_person", "label": "Contact Person",
             "value": d.get("contact_person", "")},
            {"key": "phone", "label": "Phone", "value": d.get("phone", "")},
            {"key": "email", "label": "Email", "value": d.get("email", "")},
            {"key": "address", "label": "Address", "value": d.get("address", "")},
            {"key": "outstanding_balance", "label": "Outstanding Balance",
             "value": d.get("outstanding_balance", "0")},
        ]

    def _add_supplier(self):
        FormDialog(self, "Add Supplier", self._sup_fields(), self._save_supplier)

    def _edit_supplier(self, sid):
        rows = SupplierController.list_suppliers()
        data = next((s for s in rows if s["id"] == sid), None)
        if data:
            FormDialog(self, "Edit Supplier", self._sup_fields(data),
                       lambda f: self._save_supplier(f, sid))

    def _save_supplier(self, form, sid=None):
        form["id"] = sid
        ok, msg = SupplierController.save(form)
        if ok:
            self.refresh()
            toast(self, msg, "success")
        return ok, msg

    # ----- purchase orders ------------------------------------------------ #
    def _new_po(self):
        suppliers = SupplierController.list_suppliers()
        if not suppliers:
            toast(self, "Add a supplier first.", "warning")
            return
        products = ProductController.list_products(page_size=500)[0]
        win = ctk.CTkToplevel(self)
        win.title("New Purchase Order")
        win.geometry("560x600")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()

        sup_names = [s["name"] for s in suppliers]
        sup_lookup = {s["name"]: s["id"] for s in suppliers}
        ctk.CTkLabel(win, text="Supplier", text_color=Theme.c("text_muted")).pack(
            anchor="w", padx=18, pady=(16, 2))
        sup_menu = ctk.CTkOptionMenu(win, values=sup_names,
                                     fg_color=Theme.c("surface_alt"))
        sup_menu.pack(fill="x", padx=18)

        ctk.CTkLabel(win, text="Items (set quantity to order)",
                     text_color=Theme.c("text_muted")).pack(anchor="w",
                                                            padx=18, pady=(12, 2))
        holder = ctk.CTkScrollableFrame(win, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=12, pady=4)

        qty_entries: dict = {}
        for p in products:
            row = ctk.CTkFrame(holder, fg_color=Theme.c("surface"),
                               corner_radius=10)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=f"{p['name']}  (cost {money(p['purchase_price'])})",
                         text_color=Theme.c("text")).pack(side="left", padx=10,
                                                          pady=6)
            e = ctk.CTkEntry(row, width=70, placeholder_text="0")
            e.pack(side="right", padx=10)
            qty_entries[p["id"]] = (e, p["purchase_price"])

        def submit():
            items = []
            for pid, (entry, cost) in qty_entries.items():
                q = safe_int(entry.get())
                if q > 0:
                    items.append({"product_id": pid, "quantity": q,
                                  "unit_cost": cost})
            ok, msg = SupplierController.create_order(
                sup_lookup[sup_menu.get()], items)
            toast(self, msg, "success" if ok else "error")
            if ok:
                win.destroy()
                self.tabs.set("Purchase Orders")
                self.refresh()

        primary_button(win, "Create Order", submit, width=160).pack(pady=12)

    def _open_po(self, po_id):
        rows = SupplierController.list_orders()
        data = next((r for r in rows if r["id"] == po_id), None)
        if not data:
            return
        if data["status"] == "received":
            toast(self, "Order already received.", "info")
            return
        ConfirmDialog(
            self, "Receive Order",
            f"Receive {data['po_number']} and add stock?",
            lambda: self._receive(po_id), danger=False)

    def _receive(self, po_id):
        ok, msg = SupplierController.receive_order(po_id)
        self.refresh()
        toast(self, msg, "success" if ok else "error")
