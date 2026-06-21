"""Products screen: searchable paginated table + add/edit/delete + import/export."""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from config.settings import PAGE_SIZE
from controllers.auth_controller import Session
from controllers.product_controller import ProductController
from utils.barcode_util import generate_barcode
from utils.helpers import money
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog, FormDialog
from views.components.widgets import (
    DataTable, danger_button, ghost_button, primary_button, toast,
)

COLUMNS = [("Name", 200), ("SKU", 90), ("Category", 110), ("Price", 80),
           ("Stock", 70), ("Status", 90)]


class ProductsView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.page = 1
        self.total = 0
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._build_toolbar()
        self.table = DataTable(self, COLUMNS, on_row_click=self._edit)
        self.table.grid(row=1, column=0, sticky="nsew", pady=(8, 6))
        self._build_pager()

    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(0, weight=1)
        self.search = ctk.CTkEntry(bar, height=42, corner_radius=12,
                                   placeholder_text="🔍  Search name / SKU / barcode")
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search.bind("<KeyRelease>", lambda e: self._reset_and_load())

        # Action buttons appear only for roles with the matching capability.
        col = 1
        if Session.can("product.import"):
            ghost_button(bar, "Import", self._import, width=90).grid(
                row=0, column=col, padx=3); col += 1
        if Session.can("product.export"):
            ghost_button(bar, "Export", self._export, width=90).grid(
                row=0, column=col, padx=3); col += 1
        if Session.can("product.bulk"):
            ghost_button(bar, "Bulk +%", self._bulk, width=90).grid(
                row=0, column=col, padx=3); col += 1
        if Session.can("product.create"):
            primary_button(bar, "＋ Add Product", self._add, width=140).grid(
                row=0, column=col, padx=(3, 0))
        else:
            ctk.CTkLabel(bar, text="👁 View-only access",
                         text_color=Theme.c("text_muted"),
                         font=("Segoe UI", 12)).grid(row=0, column=col, padx=8)

    def _build_pager(self):
        pager = ctk.CTkFrame(self, fg_color="transparent")
        pager.grid(row=2, column=0, sticky="ew")
        self.prev_btn = ghost_button(pager, "‹ Prev", self._prev, width=80)
        self.prev_btn.pack(side="left")
        self.page_lbl = ctk.CTkLabel(pager, text="Page 1",
                                     text_color=Theme.c("text_muted"))
        self.page_lbl.pack(side="left", padx=12)
        self.next_btn = ghost_button(pager, "Next ›", self._next, width=80)
        self.next_btn.pack(side="left")

    # ----- data ----------------------------------------------------------- #
    def refresh(self):
        rows, self.total = ProductController.list_products(
            search=self.search.get(), page=self.page, page_size=PAGE_SIZE)
        table_rows, ids, colors = [], [], []
        for p in rows:
            status = "Low" if p["low_stock"] else "OK"
            color = Theme.c("danger") if p["low_stock"] else Theme.c("accent")
            table_rows.append([p["name"], p["sku"] or "-", p["category"] or "-",
                               money(p["selling_price"]), p["stock_quantity"],
                               status])
            ids.append(p["id"]); colors.append(color)
        self.table.set_rows(table_rows, ids, colors)
        pages = max(1, (self.total + PAGE_SIZE - 1) // PAGE_SIZE)
        self.page_lbl.configure(text=f"Page {self.page} / {pages}  ·  {self.total} items")

    def _reset_and_load(self):
        self.page = 1
        self.refresh()

    def _prev(self):
        if self.page > 1:
            self.page -= 1
            self.refresh()

    def _next(self):
        if self.page * PAGE_SIZE < self.total:
            self.page += 1
            self.refresh()

    def focus_search(self):
        self.search.focus()

    # ----- form ----------------------------------------------------------- #
    def _fields(self, data: dict | None = None):
        data = data or {}
        cats = ProductController.categories()
        sups = ProductController.suppliers()
        cat_names = [c["name"] for c in cats] or ["(none)"]
        sup_names = ["(none)"] + [s["name"] for s in sups]
        self._cat_lookup = {c["name"]: c["id"] for c in cats}
        self._sup_lookup = {s["name"]: s["id"] for s in sups}
        return [
            {"key": "name", "label": "Product Name *", "value": data.get("name", "")},
            {"key": "sku", "label": "SKU", "value": data.get("sku", "")},
            {"key": "barcode", "label": "Barcode", "value": data.get("barcode", "")},
            {"key": "category", "label": "Category", "type": "combo",
             "values": cat_names, "value": data.get("category", cat_names[0])},
            {"key": "supplier", "label": "Supplier", "type": "combo",
             "values": sup_names, "value": data.get("supplier", "(none)")},
            {"key": "purchase_price", "label": "Purchase Price",
             "value": data.get("purchase_price", "0")},
            {"key": "selling_price", "label": "Selling Price",
             "value": data.get("selling_price", "0")},
            {"key": "discount", "label": "Discount %", "value": data.get("discount", "0")},
            {"key": "tax", "label": "Tax %", "value": data.get("tax", "0")},
            {"key": "stock_quantity", "label": "Stock Quantity",
             "value": data.get("stock_quantity", "0")},
            {"key": "min_stock", "label": "Minimum Stock",
             "value": data.get("min_stock", "10")},
            {"key": "expiry_date", "label": "Expiry (YYYY-MM-DD)",
             "value": data.get("expiry_date", "")},
        ]

    def _add(self):
        FormDialog(self, "Add Product", self._fields(), self._save)

    def _edit(self, product_id: int):
        data = ProductController.get(product_id)
        if not data:
            return
        if not Session.can("product.edit"):
            toast(self, "View-only access — you can't edit products.", "warning")
            return
        FormDialog(self, "Edit Product", self._fields(data),
                   lambda d: self._save(d, product_id))

    def _save(self, form: dict, product_id: int | None = None):
        payload = dict(form)
        payload["id"] = product_id
        payload["category_id"] = self._cat_lookup.get(form.get("category"))
        payload["supplier_id"] = self._sup_lookup.get(form.get("supplier"))
        ok, msg = ProductController.save(payload)
        if ok:
            self.refresh()
            toast(self, msg, "success")
        return ok, msg

    # ----- import / export / bulk / barcode ------------------------------- #
    def _import(self):
        path = filedialog.askopenfilename(
            title="Import products CSV",
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            imported, skipped = ProductController.import_csv(path)
            self._reset_and_load()
            toast(self, f"Imported {imported}, skipped {skipped}.", "success")
        except Exception as exc:
            toast(self, f"Import failed: {exc}", "error")

    def _export(self):
        path = filedialog.asksaveasfilename(
            title="Export products", defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")], initialfile="products.csv")
        if not path:
            return
        try:
            n = ProductController.export_csv(path)
            toast(self, f"Exported {n} products.", "success")
        except Exception as exc:
            toast(self, f"Export failed: {exc}", "error")

    def _bulk(self):
        cats = ProductController.categories()
        names = ["All categories"] + [c["name"] for c in cats]
        lookup = {c["name"]: c["id"] for c in cats}

        def submit(d):
            from utils.helpers import safe_float
            cid = lookup.get(d.get("category"))
            pct = safe_float(d.get("pct"))
            n = ProductController.bulk_price_update(cid, pct)
            self.refresh()
            toast(self, f"Updated {n} products by {pct}%.", "success")
            return True, ""

        FormDialog(self, "Bulk Price Update", [
            {"key": "category", "label": "Category", "type": "combo",
             "values": names, "value": names[0]},
            {"key": "pct", "label": "Increase by %", "value": "10"},
        ], submit)
