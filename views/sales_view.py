"""
Sales / POS screen.

Left  : product search + barcode entry + touch-friendly product grid.
Right : cart with quantity controls, totals, customer & payment, checkout.
Also  : hold/resume bills, returns via sales history, receipt preview & print.
"""
from __future__ import annotations

import customtkinter as ctk

from controllers.cart_store import cart
from controllers.customer_controller import CustomerController
from controllers.product_controller import ProductController
from controllers.sales_controller import CartLine, SalesController
from utils.helpers import money, safe_float
from utils.receipt import build_receipt_pdf, print_file_windows
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog
from views.components.widgets import (
    danger_button, ghost_button, primary_button, toast,
)


class SalesView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.store = cart                       # shared with the Customer Cart
        self.customers: list[dict] = []
        self.selected_customer_id: int | None = None
        self.last_sale: dict | None = None

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)

        self._build_catalog()
        self._build_cart()
        # Keep this screen in sync when the basket changes elsewhere.
        self.store.subscribe(self._render_cart)

    # ------------------------------------------------------------------ #
    # Left: catalog
    # ------------------------------------------------------------------ #
    def _build_catalog(self):
        left = ctk.CTkFrame(self, fg_color=Theme.c("surface"), corner_radius=16,
                            border_width=1, border_color=Theme.c("border"))
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)

        bar = ctk.CTkFrame(left, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        bar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            bar, height=44, corner_radius=12,
            placeholder_text="🔍  Search products by name / SKU…")
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", lambda e: self._load_products())

        self.barcode_entry = ctk.CTkEntry(
            bar, height=44, width=200, corner_radius=12,
            placeholder_text="📷  Scan barcode → Enter")
        self.barcode_entry.grid(row=0, column=1)
        self.barcode_entry.bind("<Return>", self._on_barcode)

        # category filter chips
        self.cat_bar = ctk.CTkFrame(left, fg_color="transparent")
        self.cat_bar.grid(row=1, column=0, sticky="ew", padx=14, pady=(2, 6))
        self.active_category = None

        self.product_grid = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.product_grid.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 10))
        for i in range(3):
            self.product_grid.grid_columnconfigure(i, weight=1, uniform="prod")

    def _build_categories(self):
        for w in self.cat_bar.winfo_children():
            w.destroy()
        cats = [{"id": None, "name": "All"}] + ProductController.categories()
        for c in cats:
            active = c["id"] == self.active_category
            ctk.CTkButton(
                self.cat_bar, text=c["name"], height=30, corner_radius=15,
                fg_color=Theme.c("primary") if active else Theme.c("surface_alt"),
                text_color="#fff" if active else Theme.c("text"),
                hover_color=Theme.c("primary_hover"), font=("Segoe UI", 12),
                command=lambda cid=c["id"]: self._filter_cat(cid)).pack(
                side="left", padx=3)

    def _filter_cat(self, cid):
        self.active_category = cid
        self._build_categories()
        self._load_products()

    def _load_products(self):
        for w in self.product_grid.winfo_children():
            w.destroy()
        rows, _ = ProductController.list_products(
            search=self.search_entry.get(), page_size=60,
            category_id=self.active_category)
        if not rows:
            ctk.CTkLabel(self.product_grid, text="No products found.",
                         text_color=Theme.c("text_muted")).grid(
                row=0, column=0, columnspan=3, pady=30)
            return
        for idx, p in enumerate(rows):
            self._product_tile(p, idx)

    def _product_tile(self, p: dict, idx: int):
        out = p["stock_quantity"] <= 0
        tile = ctk.CTkFrame(self.product_grid, fg_color=Theme.c("surface_alt"),
                            corner_radius=14, height=110)
        tile.grid(row=idx // 3, column=idx % 3, padx=6, pady=6, sticky="nsew")
        tile.grid_propagate(False)

        ctk.CTkLabel(tile, text=p["name"], font=("Segoe UI Semibold", 13),
                     text_color=Theme.c("text"), wraplength=150,
                     justify="left").pack(anchor="w", padx=12, pady=(12, 2))
        ctk.CTkLabel(tile, text=money(p["selling_price"]),
                     font=("Segoe UI Semibold", 15),
                     text_color=Theme.c("primary")).pack(anchor="w", padx=12)
        stock_color = Theme.c("danger") if out else Theme.c("text_muted")
        ctk.CTkLabel(tile, text=f"Stock: {p['stock_quantity']}",
                     font=("Segoe UI", 11), text_color=stock_color).pack(
            anchor="w", padx=12, pady=(0, 8))

        if not out:
            for w in (tile, *tile.winfo_children()):
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda e, prod=p: self._add_to_cart(prod))

    def _on_barcode(self, _event=None):
        code = self.barcode_entry.get().strip()
        self.barcode_entry.delete(0, "end")
        if not code:
            return
        p = ProductController.get_by_barcode(code)
        if not p:
            toast(self, f"No product for barcode {code}", "warning")
            return
        self._add_to_cart(p)

    # ------------------------------------------------------------------ #
    # Right: cart
    # ------------------------------------------------------------------ #
    def _build_cart(self):
        right = ctk.CTkFrame(self, fg_color=Theme.c("surface"), corner_radius=16,
                             border_width=1, border_color=Theme.c("border"))
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(right, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 4))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text="🧾 Current Sale",
                     font=("Segoe UI Semibold", 18),
                     text_color=Theme.c("text")).grid(row=0, column=0, sticky="w")
        ghost_button(head, "Held bills", self._show_held, width=100).grid(
            row=0, column=1, padx=(6, 0))

        # customer selector
        cust = ctk.CTkFrame(right, fg_color="transparent")
        cust.grid(row=1, column=0, sticky="ew", padx=16, pady=4)
        cust.grid_columnconfigure(0, weight=1)
        self.customer_menu = ctk.CTkOptionMenu(
            cust, values=["Walk-in Customer"], height=38, corner_radius=10,
            fg_color=Theme.c("surface_alt"), button_color=Theme.c("primary"),
            command=self._on_customer)
        self.customer_menu.grid(row=0, column=0, sticky="ew")

        self.cart_holder = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.cart_holder.grid(row=2, column=0, sticky="nsew", padx=10, pady=8)

        # totals + payment
        foot = ctk.CTkFrame(right, fg_color=Theme.c("surface_alt"),
                            corner_radius=14)
        foot.grid(row=3, column=0, sticky="ew", padx=12, pady=(4, 12))
        foot.grid_columnconfigure(1, weight=1)

        self.lbl_sub = self._total_row(foot, 0, "Subtotal")
        self.lbl_disc = self._total_row(foot, 1, "Discount")
        self.lbl_tax = self._total_row(foot, 2, "Tax")
        self.lbl_grand = self._total_row(foot, 3, "TOTAL", big=True)

        pay = ctk.CTkFrame(foot, fg_color="transparent")
        pay.grid(row=4, column=0, columnspan=2, sticky="ew", padx=12, pady=(6, 4))
        pay.grid_columnconfigure((0, 1), weight=1)
        self.payment_menu = ctk.CTkOptionMenu(
            pay, values=["Cash", "Card", "UPI", "Wallet", "Split"], height=36,
            corner_radius=10, fg_color=Theme.c("surface"),
            button_color=Theme.c("primary"))
        self.payment_menu.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.paid_entry = ctk.CTkEntry(pay, height=36, corner_radius=10,
                                       placeholder_text="Amount paid")
        self.paid_entry.grid(row=0, column=1, sticky="ew")

        actions = ctk.CTkFrame(foot, fg_color="transparent")
        actions.grid(row=5, column=0, columnspan=2, sticky="ew", padx=12,
                     pady=(6, 10))
        actions.grid_columnconfigure((0, 1, 2), weight=1)
        ghost_button(actions, "Hold", self._hold, width=80).grid(
            row=0, column=0, sticky="ew", padx=2)
        danger_button(actions, "Cancel", self._cancel, width=80).grid(
            row=0, column=1, sticky="ew", padx=2)
        primary_button(actions, "Checkout", self._checkout, width=120).grid(
            row=0, column=2, sticky="ew", padx=2)

    def _total_row(self, master, row, label, big=False):
        ctk.CTkLabel(master, text=label,
                     font=("Segoe UI Semibold" if big else "Segoe UI",
                           16 if big else 13),
                     text_color=Theme.c("text")).grid(
            row=row, column=0, sticky="w", padx=14, pady=(8 if big else 3, 3))
        val = ctk.CTkLabel(master, text=money(0),
                           font=("Segoe UI Semibold", 18 if big else 13),
                           text_color=Theme.c("primary") if big else Theme.c("text"))
        val.grid(row=row, column=1, sticky="e", padx=14, pady=(8 if big else 3, 3))
        return val

    # ----- cart operations ------------------------------------------------ #
    def _add_to_cart(self, product: dict):
        ok, msg = self.store.add_product(product)
        if not ok:
            toast(self, msg, "warning")

    def _change_qty(self, line: CartLine, delta: int):
        self.store.change_qty(line.product_id, delta)

    def _render_cart(self):
        if not self.cart_holder.winfo_exists():
            return
        for w in self.cart_holder.winfo_children():
            w.destroy()
        if self.store.is_empty():
            ctk.CTkLabel(self.cart_holder, text="🛒  Cart is empty\nScan or tap a product",
                         text_color=Theme.c("text_muted"),
                         font=("Segoe UI", 13), justify="center").pack(pady=40)
        for ln in self.store.lines:
            self._cart_row(ln)
        self._recalc()

    def _cart_row(self, ln: CartLine):
        row = ctk.CTkFrame(self.cart_holder, fg_color=Theme.c("surface_alt"),
                           corner_radius=12)
        row.pack(fill="x", pady=3, padx=2)
        row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(row, text=ln.name, font=("Segoe UI Semibold", 13),
                     text_color=Theme.c("text"), anchor="w",
                     wraplength=180).grid(row=0, column=0, sticky="w",
                                          padx=10, pady=(8, 0))
        ctk.CTkLabel(row, text=f"{money(ln.unit_price)} ea",
                     font=("Segoe UI", 11), text_color=Theme.c("text_muted"),
                     anchor="w").grid(row=1, column=0, sticky="w", padx=10,
                                      pady=(0, 8))

        qty = ctk.CTkFrame(row, fg_color="transparent")
        qty.grid(row=0, column=1, rowspan=2, padx=8)
        ctk.CTkButton(qty, text="−", width=30, height=30, corner_radius=8,
                      fg_color=Theme.c("surface"), text_color=Theme.c("text"),
                      command=lambda: self._change_qty(ln, -1)).pack(side="left")
        ctk.CTkLabel(qty, text=str(ln.qty), width=34,
                     font=("Segoe UI Semibold", 14),
                     text_color=Theme.c("text")).pack(side="left")
        ctk.CTkButton(qty, text="+", width=30, height=30, corner_radius=8,
                      fg_color=Theme.c("primary"),
                      command=lambda: self._change_qty(ln, 1)).pack(side="left")

        ctk.CTkLabel(row, text=money(ln.total), font=("Segoe UI Semibold", 13),
                     text_color=Theme.c("accent"), width=70, anchor="e").grid(
            row=0, column=2, rowspan=2, padx=(4, 10))

    def _recalc(self):
        t = self.store.totals()
        self.lbl_sub.configure(text=money(t["subtotal"]))
        self.lbl_disc.configure(text="-" + money(t["discount"]))
        self.lbl_tax.configure(text=money(t["tax"]))
        self.lbl_grand.configure(text=money(t["grand"]))

    # ----- customer ------------------------------------------------------- #
    def _on_customer(self, name: str):
        match = next((c for c in self.customers if c["name"] == name), None)
        self.selected_customer_id = match["id"] if match else None

    def _load_customers(self):
        self.customers = CustomerController.list_customers()
        names = [c["name"] for c in self.customers] or ["Walk-in Customer"]
        self.customer_menu.configure(values=names)
        self.customer_menu.set(names[0])
        self._on_customer(names[0])

    # ----- checkout / hold / cancel --------------------------------------- #
    def _checkout(self):
        if self.store.is_empty():
            toast(self, "Cart is empty.", "warning")
            return
        grand = self.store.totals()["grand"]
        paid = safe_float(self.paid_entry.get(), grand)
        if paid < grand:
            toast(self, "Paid amount is less than total.", "warning")
            return
        ok, msg, sale = SalesController.checkout(
            self.store.lines, self.selected_customer_id,
            self.payment_menu.get(), paid)
        if not ok:
            toast(self, msg, "error")
            return
        self.last_sale = sale
        toast(self, f"{msg}  Change: {money(sale['change_amount'])}", "success")
        self._show_receipt(sale)
        self._clear_cart()

    def _hold(self):
        if self.store.is_empty():
            return
        ok, msg, _ = SalesController.checkout(
            self.store.lines, self.selected_customer_id, self.payment_menu.get(),
            0, status="held")
        toast(self, msg, "success" if ok else "error")
        if ok:
            self._clear_cart()

    def _cancel(self):
        if self.store.is_empty():
            return
        ConfirmDialog(self, "Cancel sale", "Discard the current cart?",
                      self._clear_cart)

    def _clear_cart(self):
        self.store.clear()            # notifies → re-renders the cart
        self.paid_entry.delete(0, "end")
        self._load_products()

    def _show_held(self):
        held = SalesController.held_bills()
        win = ctk.CTkToplevel(self)
        win.title("Held Bills")
        win.geometry("420x460")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()
        ctk.CTkLabel(win, text="Held Bills", font=("Segoe UI Semibold", 18),
                     text_color=Theme.c("text")).pack(anchor="w", padx=18,
                                                      pady=(16, 8))
        holder = ctk.CTkScrollableFrame(win, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=12, pady=8)
        if not held:
            ctk.CTkLabel(holder, text="No held bills.",
                         text_color=Theme.c("text_muted")).pack(pady=20)
        for h in held:
            row = ctk.CTkFrame(holder, fg_color=Theme.c("surface"),
                               corner_radius=10)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=f"{h['invoice_no']} · {money(h['grand_total'])}",
                         text_color=Theme.c("text")).pack(side="left", padx=10,
                                                          pady=8)
            primary_button(row, "Resume",
                           lambda sid=h["id"]: self._resume(sid, win),
                           width=90).pack(side="right", padx=8)

    def _resume(self, sale_id: int, win):
        data = SalesController.resume_bill(sale_id)
        win.destroy()
        if not data:
            toast(self, "Could not resume.", "error")
            return
        self._clear_cart()
        for ln in data["lines"]:
            p = ProductController.get(ln["product_id"])
            if p:
                self.store.add_product(p, ln["qty"])
        toast(self, "Bill resumed.", "success")

    # ----- receipt -------------------------------------------------------- #
    def _show_receipt(self, sale: dict):
        win = ctk.CTkToplevel(self)
        win.title(f"Receipt {sale['invoice_no']}")
        win.geometry("360x560")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()

        box = ctk.CTkScrollableFrame(win, fg_color=Theme.c("surface"),
                                     corner_radius=12)
        box.pack(fill="both", expand=True, padx=14, pady=14)

        def line(text, **kw):
            ctk.CTkLabel(box, text=text, text_color=Theme.c("text"),
                         font=kw.get("font", ("Consolas", 12)),
                         anchor=kw.get("anchor", "center"),
                         justify="center").pack(fill="x", pady=1)

        from utils.helpers import get_setting
        line(get_setting("business_name", "Nova Retail"),
             font=("Segoe UI Semibold", 16))
        line(get_setting("address", ""), font=("Segoe UI", 10))
        line("─" * 34)
        line(f"Invoice: {sale['invoice_no']}", anchor="w")
        line(f"Date   : {sale['date']}", anchor="w")
        line(f"Cashier: {sale['cashier']}", anchor="w")
        line(f"Customer: {sale['customer']}", anchor="w")
        line("─" * 34)
        for it in sale["items"]:
            line(f"{it['name'][:30]}", anchor="w")
            line(f"  {it['qty']} x {money(it['unit_price'])}"
                 f"{money(it['line_total']):>14}", anchor="w")
        line("─" * 34)
        line(f"Subtotal {money(sale['subtotal']):>22}", anchor="w")
        line(f"Tax      {money(sale['tax_total']):>22}", anchor="w")
        line(f"TOTAL    {money(sale['grand_total']):>22}",
             font=("Segoe UI Semibold", 14), anchor="w")
        line(f"Paid     {money(sale['paid_amount']):>22}", anchor="w")
        line(f"Change   {money(sale['change_amount']):>22}", anchor="w")
        line("─" * 34)
        line(get_setting("invoice_footer", "Thank you!"),
             font=("Segoe UI Semibold", 12))

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill="x", padx=14, pady=(0, 14))
        primary_button(btns, "🖨 Print", lambda: self._print_receipt(sale),
                       width=150).pack(side="left", expand=True, padx=4)
        ghost_button(btns, "Close", win.destroy, width=120).pack(
            side="right", expand=True, padx=4)

    def _print_receipt(self, sale: dict):
        path = build_receipt_pdf(sale, sale["items"])
        if path and print_file_windows(path):
            toast(self, "Sent to printer.", "success")
        else:
            toast(self, "Receipt saved to /receipts.", "info")

    def print(self):  # Ctrl+P delegate
        if self.last_sale:
            self._print_receipt(self.last_sale)

    def focus_search(self):  # Ctrl+F delegate
        self.search_entry.focus()

    # ----- lifecycle ------------------------------------------------------ #
    def refresh(self):
        self._build_categories()
        self._load_products()
        self._load_customers()
        self._render_cart()
