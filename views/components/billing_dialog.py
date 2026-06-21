"""
Billing / payment screen (Aronium-style, full-window, two panes).

LEFT  : persistent "Items" panel — line items + Subtotal / Tax / Total (and the
        tendered/change lines once paid).
RIGHT : "Actions" — top bar (Cancel · Discount · Rounds · Customer), payment-type
        buttons (Cash / UPI / Card / Credit / Split), a large Total/Paid readout
        and a numeric keypad. After confirming, the panel turns into a receipt
        chooser (Print receipt / Print invoice / Send email / Save as PDF /
        Add notes / Done) showing the change due.
"""
from __future__ import annotations

import customtkinter as ctk

from controllers.sales_controller import SalesController
from database.db import session_scope
from models import Sale
from utils.fonts import F
from utils.helpers import get_setting, money, open_file, safe_float
from utils.receipt import build_receipt_pdf, print_file_windows
from utils.theme import Theme
from views.components.dialogs import FormDialog
from views.components.widgets import toast

_TYPES = ["Cash", "UPI", "Card", "Credit"]
_SPLIT_METHODS = ["Cash", "Card", "UPI", "Wallet", "Gift Card"]


class BillingDialog(ctk.CTkToplevel):
    def __init__(self, master, context: dict, preselect: str = "Cash",
                 on_complete=None):
        super().__init__(master)
        self.ctx = context
        self.base_total = round(context["total"], 2)
        self.on_complete = on_complete
        self.method = preselect if preselect in _TYPES else "Cash"
        self.amount_str = ""
        self.split_mode = preselect == "Split"
        self.splits: list[dict] = []
        self.dialog_discount = 0.0
        self.round_adjust = 0.0
        self._type_btns: dict = {}
        self.sale = None

        self.title("Billing")
        self.configure(fg_color=Theme.c("bg"))
        self.grab_set()
        try:
            self.state("zoomed")              # maximize on Windows
        except Exception:
            self.geometry("1280x800")

        self.grid_columnconfigure(0, weight=0, minsize=330)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_items_panel()
        self.right = ctk.CTkFrame(self, fg_color="transparent")
        self.right.grid(row=0, column=1, sticky="nsew")
        self._build_pay_stage()

    # ------------------------------------------------------------------ #
    # Computed total
    # ------------------------------------------------------------------ #
    def total(self) -> float:
        return max(round(self.base_total - self.dialog_discount
                         + self.round_adjust, 2), 0)

    def paid_value(self) -> float:
        return safe_float(self.amount_str) if self.amount_str else self.total()

    # ================================================================== #
    # LEFT — Items panel
    # ================================================================== #
    def _build_items_panel(self):
        panel = ctk.CTkFrame(self, fg_color=Theme.c("surface"), corner_radius=0)
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_rowconfigure(1, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(panel, text="Items", font=F(20, True),
                     text_color=Theme.c("primary")).grid(
            row=0, column=0, sticky="w", padx=20, pady=(18, 10))

        body = ctk.CTkScrollableFrame(panel, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=8)
        for ln in self.ctx["lines"]:
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=6)
            row.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(row, text=ln.name, font=F(14, True),
                         text_color=Theme.c("text"), anchor="w").grid(
                row=0, column=0, sticky="w")
            ctk.CTkLabel(row, text=money(ln.total), font=F(14, True),
                         text_color=Theme.c("text")).grid(row=0, column=1,
                                                          sticky="e")
            ctk.CTkLabel(row, text=f"{ln.qty} x {money(ln.unit_price)}",
                         font=F(11), text_color=Theme.c("text_muted"),
                         anchor="w").grid(row=1, column=0, sticky="w")

        self.totals_box = ctk.CTkFrame(panel, fg_color="transparent")
        self.totals_box.grid(row=2, column=0, sticky="ew", padx=20, pady=(8, 18))
        self.totals_box.grid_columnconfigure(0, weight=1)
        self._render_totals_box()

    def _render_totals_box(self):
        for w in self.totals_box.winfo_children():
            w.destroy()

        def row(label, value, big=False, color=None, r=0):
            ctk.CTkLabel(self.totals_box, text=label,
                         font=F(18 if big else 13, big),
                         text_color=color or Theme.c("text")).grid(
                row=r, column=0, sticky="w", pady=(6 if big else 2))
            ctk.CTkLabel(self.totals_box, text=value,
                         font=F(18 if big else 13, big),
                         text_color=color or Theme.c("text")).grid(
                row=r, column=1, sticky="e", pady=(6 if big else 2))

        row("Subtotal", money(self.ctx.get("subtotal", 0)), r=0)
        row("Tax", money(self.ctx.get("tax", 0)), r=1)
        if self.dialog_discount:
            row("Discount", "-" + money(self.dialog_discount), r=2,
                color=Theme.c("warning"))
        ctk.CTkFrame(self.totals_box, height=1, fg_color=Theme.c("border")).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=6)
        row("Total", money(self.total()), big=True, color=Theme.c("primary"), r=4)
        if self.sale:
            row("Paid", money(self.sale["paid_amount"]), r=5,
                color=Theme.c("text_muted"))
            row("Change", money(self.sale["change_amount"]), r=6,
                color=Theme.c("accent"))

    # ================================================================== #
    # RIGHT — Payment stage
    # ================================================================== #
    def _clear_right(self):
        for w in self.right.winfo_children():
            w.destroy()

    def _build_pay_stage(self):
        self._clear_right()
        self.right.grid_columnconfigure(0, weight=0, minsize=210)
        self.right.grid_columnconfigure(1, weight=1)
        self.right.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(self.right, text="Actions", font=F(20, True),
                     text_color=Theme.c("text")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=24, pady=(18, 8))

        # --- top action bar ---
        topbar = ctk.CTkFrame(self.right, fg_color="transparent")
        topbar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=24,
                    pady=(0, 16))
        ctk.CTkButton(topbar, text="✕   Cancel", width=150, height=56,
                      corner_radius=10, fg_color=Theme.c("danger"),
                      hover_color="#c2362f", font=F(15, True),
                      command=self.destroy).pack(side="left")
        for label, icon, cmd in (("Customer", "👤", self._pick_customer),
                                 ("Rounds", "🪙", self._round_off),
                                 ("Discount", "％", self._discount)):
            ctk.CTkButton(topbar, text=f"{icon}  {label}", width=150, height=56,
                          corner_radius=10, fg_color=Theme.c("surface_alt"),
                          hover_color=Theme.c("hover"), text_color=Theme.c("text"),
                          font=F(14), command=cmd).pack(side="right", padx=(10, 0))

        # --- payment type column ---
        types = ctk.CTkFrame(self.right, fg_color="transparent")
        types.grid(row=2, column=0, sticky="nw", padx=(24, 12))
        ctk.CTkLabel(types, text="Payment type", font=F(18),
                     text_color=Theme.c("text")).pack(anchor="w", pady=(0, 10))
        for t in _TYPES:
            b = ctk.CTkButton(types, text=t, width=190, height=58,
                              corner_radius=10, fg_color=Theme.c("surface_alt"),
                              hover_color=Theme.c("hover"),
                              text_color=Theme.c("text"), font=F(15),
                              command=lambda m=t: self._choose_type(m))
            b.pack(pady=5)
            self._type_btns[t] = b
        split_b = ctk.CTkButton(types, text="≡＋  Split payments", width=190,
                                height=58, corner_radius=10,
                                fg_color=Theme.c("surface_alt"),
                                hover_color=Theme.c("hover"),
                                text_color=Theme.c("text"), font=F(15),
                                command=self._choose_split)
        split_b.pack(pady=5)
        self._type_btns["Split"] = split_b

        # --- payment detail + keypad ---
        self.detail = ctk.CTkFrame(self.right, fg_color="transparent")
        self.detail.grid(row=2, column=1, sticky="nsew", padx=12)
        self.detail.grid_columnconfigure(0, weight=1)
        self.detail.grid_rowconfigure(1, weight=1)

        self._highlight_type()
        self._render_detail()

    def _highlight_type(self):
        active = "Split" if self.split_mode else self.method
        for t, b in self._type_btns.items():
            on = t == active
            b.configure(fg_color=Theme.c("primary") if on else Theme.c("surface_alt"),
                        text_color="#ffffff" if on else Theme.c("text"))

    def _choose_type(self, method):
        self.method = method
        self.split_mode = False
        self.amount_str = ""
        self._highlight_type()
        self._render_detail()

    def _choose_split(self):
        self.split_mode = True
        self.amount_str = ""
        self._highlight_type()
        self._render_detail()

    # ----- detail panels -------------------------------------------------- #
    def _render_detail(self):
        for w in self.detail.winfo_children():
            w.destroy()
        if self.split_mode:
            self._detail_split()
        else:
            self._detail_simple()
        self._build_keypad()

    def _detail_simple(self):
        box = ctk.CTkFrame(self.detail, fg_color="transparent")
        box.grid(row=0, column=0, sticky="new", pady=(36, 0))
        box.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(box, text="Payment", font=F(20),
                     text_color=Theme.c("text")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 18))

        ctk.CTkLabel(box, text="Total:", font=F(18),
                     text_color=Theme.c("text_muted")).grid(
            row=1, column=0, sticky="w")
        ctk.CTkLabel(box, text=money(self.total()), font=F(30, True),
                     text_color=Theme.c("primary")).grid(
            row=1, column=1, sticky="e")

        ctk.CTkLabel(box, text="✎  Paid:", font=F(18),
                     text_color=Theme.c("text_muted")).grid(
            row=2, column=0, sticky="w", pady=(14, 0))
        self.paid_lbl = ctk.CTkLabel(box, text=money(self.paid_value()),
                                     font=F(34, True), text_color=Theme.c("text"))
        self.paid_lbl.grid(row=2, column=1, sticky="e", pady=(14, 0))
        ctk.CTkFrame(box, height=2, fg_color=Theme.c("primary")).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(2, 0))

        self.change_hint = ctk.CTkLabel(box, text="", font=F(14, True),
                                        text_color=Theme.c("accent"))
        self.change_hint.grid(row=4, column=1, sticky="e", pady=(8, 0))
        self._update_simple()

    def _update_simple(self):
        paid = self.paid_value()
        self.paid_lbl.configure(text=money(paid))
        change = paid - self.total()
        if change >= 0:
            self.change_hint.configure(text=f"Change: {money(change)}",
                                       text_color=Theme.c("accent"))
        else:
            self.change_hint.configure(text=f"Balance: {money(-change)}",
                                       text_color=Theme.c("warning"))

    def _detail_split(self):
        box = ctk.CTkFrame(self.detail, fg_color="transparent")
        box.grid(row=0, column=0, sticky="new", pady=(20, 0))
        box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text="Split payments", font=F(20),
                     text_color=Theme.c("text")).pack(anchor="w", pady=(0, 10))

        adder = ctk.CTkFrame(box, fg_color=Theme.c("surface_alt"),
                             corner_radius=12)
        adder.pack(fill="x")
        adder.grid_columnconfigure(1, weight=1)
        self.split_method = "Cash"
        self.split_menu = ctk.CTkOptionMenu(
            adder, values=_SPLIT_METHODS, width=120,
            fg_color=Theme.c("surface"), button_color=Theme.c("primary"),
            command=lambda v: setattr(self, "split_method", v))
        self.split_menu.grid(row=0, column=0, padx=(12, 8), pady=12)
        self.split_amt_lbl = ctk.CTkLabel(adder, text=money(0), font=F(20, True),
                                          text_color=Theme.c("text"))
        self.split_amt_lbl.grid(row=0, column=1, sticky="e", padx=8)
        ctk.CTkButton(adder, text="Add", width=80, height=40, corner_radius=10,
                      fg_color=Theme.c("primary"), font=F(14, True),
                      command=self._add_split).grid(row=0, column=2, padx=(8, 12))

        self.split_list = ctk.CTkFrame(box, fg_color="transparent")
        self.split_list.pack(fill="x", pady=8)
        self.remaining_lbl = ctk.CTkLabel(box, text="", font=F(16, True))
        self.remaining_lbl.pack(anchor="e")
        self._render_splits()

    def _add_split(self):
        amt = safe_float(self.amount_str)
        if amt <= 0:
            toast(self, "Enter an amount with the keypad.", "warning")
            return
        self.splits.append({"method": self.split_method, "amount": round(amt, 2)})
        self.amount_str = ""
        self.split_amt_lbl.configure(text=money(0))
        self._render_splits()

    def _render_splits(self):
        for w in self.split_list.winfo_children():
            w.destroy()
        paid = sum(s["amount"] for s in self.splits)
        for i, s in enumerate(self.splits):
            row = ctk.CTkFrame(self.split_list, fg_color=Theme.c("surface"),
                               corner_radius=10)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=s["method"], font=F(13),
                         text_color=Theme.c("text")).pack(side="left", padx=12,
                                                          pady=8)
            ctk.CTkLabel(row, text=money(s["amount"]), font=F(13, True),
                         text_color=Theme.c("text")).pack(side="left")
            ctk.CTkButton(row, text="✕", width=28, height=28, corner_radius=8,
                          fg_color="transparent", hover_color=Theme.c("danger"),
                          text_color=Theme.c("text_muted"),
                          command=lambda idx=i: self._remove_split(idx)).pack(
                side="right", padx=8)
        remaining = round(self.total() - paid, 2)
        if remaining > 0:
            self.remaining_lbl.configure(text=f"Remaining: {money(remaining)}",
                                         text_color=Theme.c("warning"))
        else:
            self.remaining_lbl.configure(text="Fully covered ✓",
                                         text_color=Theme.c("accent"))

    def _remove_split(self, idx):
        del self.splits[idx]
        self._render_splits()

    # ----- keypad --------------------------------------------------------- #
    def _build_keypad(self):
        pad = ctk.CTkFrame(self.detail, fg_color="transparent")
        pad.grid(row=1, column=0, sticky="se", pady=(20, 24))
        keys = [["1", "2", "3", "⌫"],
                ["4", "5", "6", "C"],
                ["7", "8", "9", "⏎"],
                ["-", "0", ".", ""]]
        for r in range(4):
            pad.grid_rowconfigure(r, weight=1)
        for c in range(4):
            pad.grid_columnconfigure(c, weight=1)
        for r, row in enumerate(keys):
            for c, k in enumerate(row):
                if not k:
                    continue
                if k == "⏎":
                    ctk.CTkButton(pad, text="⏎", width=96, height=96,
                                  corner_radius=12, fg_color=Theme.c("accent"),
                                  hover_color=Theme.c("accent_hover"),
                                  font=F(26, True), command=self._confirm).grid(
                        row=2, column=3, rowspan=2, padx=5, pady=5, sticky="nsew")
                    continue
                special = k in ("⌫", "C")
                ctk.CTkButton(
                    pad, text=k, width=96, height=96, corner_radius=12,
                    fg_color=Theme.c("surface_alt"), hover_color=Theme.c("hover"),
                    text_color=Theme.c("text"), font=F(24, True),
                    command=lambda key=k: self._key(key)).grid(
                    row=r, column=c, padx=5, pady=5, sticky="nsew")

    def _key(self, k):
        if k == "C":
            self.amount_str = ""
        elif k == "⌫":
            self.amount_str = self.amount_str[:-1]
        elif k == "-":
            return
        elif k == ".":
            if "." not in self.amount_str:
                self.amount_str = (self.amount_str or "0") + "."
        else:
            self.amount_str += k
        if self.split_mode:
            self.split_amt_lbl.configure(text=money(safe_float(self.amount_str)))
        else:
            self._update_simple()

    # ----- top-bar actions ------------------------------------------------ #
    def _discount(self):
        def submit(d):
            pct = safe_float(d.get("pct"))
            if pct < 0 or pct > 100:
                return False, "Enter 0–100."
            self.dialog_discount = round(self.base_total * pct / 100.0, 2)
            self._refresh_amounts()
            return True, ""

        FormDialog(self, "Discount %", [{"key": "pct", "label": "Discount %",
                                         "value": "0"}], submit)

    def _round_off(self):
        # Round the payable total to the nearest whole unit.
        current = self.base_total - self.dialog_discount
        self.round_adjust = round(round(current) - current, 2)
        self._refresh_amounts()
        toast(self, f"Rounded to {money(self.total())}", "info")

    def _pick_customer(self):
        from controllers.customer_controller import CustomerController
        customers = CustomerController.list_customers()
        names = [c["name"] for c in customers] or ["Walk-in"]
        lookup = {c["name"]: c["id"] for c in customers}

        def submit(d):
            name = d.get("customer", "Walk-in")
            self.ctx["customer_id"] = lookup.get(name)
            self.ctx["customer_name"] = name
            toast(self, f"Customer: {name}", "success")
            return True, ""

        FormDialog(self, "Select Customer", [
            {"key": "customer", "label": "Customer", "type": "combo",
             "values": names, "value": self.ctx.get("customer_name", "Walk-in")}],
            submit)

    def _refresh_amounts(self):
        self._render_totals_box()
        if not self.split_mode and hasattr(self, "paid_lbl"):
            self._render_detail()
        elif self.split_mode:
            self._render_splits()

    # ================================================================== #
    # Confirm → create sale
    # ================================================================== #
    def _confirm(self):
        if self.split_mode:
            paid_total = sum(s["amount"] for s in self.splits)
            if paid_total + 0.001 < self.total():
                toast(self, "Split payments don't cover the total yet.", "warning")
                return
            method = "Split"
            paid = self.total()
            breakdown = ", ".join(f"{s['method']} {money(s['amount'])}"
                                  for s in self.splits)
            note = (self.ctx.get("note", "") + f" | Split: {breakdown}").strip()
        else:
            method = self.method
            paid = self.paid_value()
            note = self.ctx.get("note", "")
            if method != "Credit" and paid + 0.001 < self.total():
                toast(self, "Paid amount is less than the total.", "warning")
                return

        extra = self.ctx.get("extra_discount", 0.0) + self.dialog_discount \
            - self.round_adjust
        ok, msg, sale = SalesController.checkout(
            self.ctx["lines"], self.ctx.get("customer_id"), method, paid,
            extra_discount=extra, note=note)
        if not ok:
            toast(self, msg, "error")
            return
        self.sale = sale
        self._render_totals_box()
        self._build_complete_stage()

    # ================================================================== #
    # RIGHT — Completion stage (receipt chooser)
    # ================================================================== #
    def _build_complete_stage(self):
        self._clear_right()
        self.right.grid_columnconfigure(0, weight=1)

        topbar = ctk.CTkFrame(self.right, fg_color="transparent")
        topbar.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 0))
        topbar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(topbar, text="Actions", font=F(20, True),
                     text_color=Theme.c("text")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(topbar, text="✕", width=44, height=44, corner_radius=22,
                      fg_color=Theme.c("surface"), hover_color=Theme.c("hover"),
                      command=self._finish).grid(row=0, column=1, sticky="e")

        change = ctk.CTkFrame(self.right, fg_color="transparent")
        change.grid(row=1, column=0, pady=(30, 4))
        ctk.CTkLabel(change, text="💵", font=("Segoe UI Emoji", 30)).pack(
            side="left", padx=(0, 10))
        ctk.CTkLabel(change, text="Change:", font=F(24),
                     text_color=Theme.c("text")).pack(side="left")
        ctk.CTkLabel(change, text=money(self.sale["change_amount"]), font=F(24, True),
                     text_color=Theme.c("accent")).pack(side="left", padx=8)

        ctk.CTkLabel(self.right, text="How would the customer like their receipt?",
                     font=F(28), text_color=Theme.c("text")).grid(
            row=2, column=0, pady=(20, 30))

        grid = ctk.CTkFrame(self.right, fg_color="transparent")
        grid.grid(row=3, column=0)
        tiles = [
            ("🧾", "Print receipt", self._print_receipt),
            ("🖨", "Print invoice", self._print_receipt),
            ("✉", "Send email", self._email),
            ("📄", "Save as PDF", self._save_pdf),
            ("✎", "Add notes", self._add_notes),
        ]
        for i, (icon, label, cmd) in enumerate(tiles):
            tile = ctk.CTkButton(
                grid, text=f"{icon}\n\n{label}", width=320, height=150,
                corner_radius=14, fg_color=Theme.c("surface_alt"),
                hover_color=Theme.c("hover"), border_width=1,
                border_color=Theme.c("border"), text_color=Theme.c("text"),
                font=F(18), command=cmd)
            tile.grid(row=i // 3, column=i % 3, padx=10, pady=10)

        ctk.CTkButton(self.right, text="Done", width=200, height=58,
                      corner_radius=12, fg_color=Theme.c("accent"),
                      hover_color=Theme.c("accent_hover"), font=F(18, True),
                      command=self._finish).grid(row=4, column=0, sticky="e",
                                                 padx=24, pady=24)

    # ----- receipt actions ------------------------------------------------ #
    def _print_receipt(self):
        try:
            path = build_receipt_pdf(self.sale, self.sale["items"])
        except Exception as exc:
            toast(self, f"Could not generate receipt: {exc}", "error")
            return
        if path and print_file_windows(path):
            toast(self, "Sent to printer.", "success")
        else:
            toast(self, f"Receipt saved to {path.name}" if path
                  else "Could not print.", "info" if path else "error")

    def _save_pdf(self):
        import shutil
        from tkinter import filedialog

        # Build the receipt first, then let the user choose where to save it.
        try:
            src = build_receipt_pdf(self.sale, self.sale["items"])
        except Exception as exc:
            toast(self, f"Could not generate PDF: {exc}", "error")
            return
        if not src:
            toast(self, "Could not generate PDF.", "error")
            return
        dest = filedialog.asksaveasfilename(
            parent=self, title="Save receipt as PDF",
            defaultextension=".pdf",
            initialfile=f"{self.sale['invoice_no']}.pdf",
            filetypes=[("PDF document", "*.pdf")])
        if not dest:
            return                      # user cancelled
        try:
            shutil.copyfile(src, dest)
            toast(self, "Receipt saved as PDF.", "success")
            open_file(dest)             # open it in the default PDF viewer
        except Exception as exc:
            toast(self, f"Save failed: {exc}", "error")

    def _email(self):
        to = self.ctx.get("customer_name", "")
        toast(self, "Email receipt needs SMTP setup (Settings).", "info")

    def _add_notes(self):
        def submit(d):
            note = d.get("note", "")
            with session_scope() as s:
                sale = s.get(Sale, self.sale["id"])
                if sale:
                    sale.note = note
            toast(self, "Note saved.", "success")
            return True, ""

        FormDialog(self, "Add Notes", [{"key": "note", "label": "Note",
                                        "value": ""}], submit)

    def _finish(self):
        self.destroy()
        if self.on_complete:
            self.on_complete(self.sale)
