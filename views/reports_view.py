"""
Reports screen: choose a report + period, view in a table, export to PDF/Excel/CSV.
Also hosts a small expenses manager.
"""
from __future__ import annotations

import customtkinter as ctk

from controllers.report_controller import ExpenseController, ReportController
from utils.exporter import export_csv, export_excel, export_pdf
from utils.helpers import open_file
from utils.theme import Theme
from views.components.dialogs import FormDialog
from views.components.widgets import (
    DataTable, ghost_button, primary_button, toast,
)

REPORTS = {
    "Sales": ("sales_report", True),
    "Profit": ("profit_report", True),
    "Inventory": ("inventory_report", False),
    "Customers": ("customer_report", False),
    "Suppliers": ("supplier_report", False),
    "Tax / GST": ("tax_report", True),
    "Expenses": ("expense_report", True),
}
PERIODS = ["daily", "weekly", "monthly", "yearly", "all"]


class ReportsView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.headers: list[str] = []
        self.rows: list[list] = []
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        self.report_menu = ctk.CTkOptionMenu(
            bar, values=list(REPORTS.keys()), width=160,
            fg_color=Theme.c("surface_alt"), button_color=Theme.c("primary"),
            command=lambda _: self._generate())
        self.report_menu.pack(side="left", padx=(0, 8))
        self.period_menu = ctk.CTkOptionMenu(
            bar, values=PERIODS, width=120, fg_color=Theme.c("surface_alt"),
            button_color=Theme.c("primary"), command=lambda _: self._generate())
        self.period_menu.set("monthly")
        self.period_menu.pack(side="left", padx=(0, 8))

        ghost_button(bar, "Add Expense", self._add_expense, width=120).pack(
            side="left", padx=(0, 8))
        primary_button(bar, "PDF", lambda: self._export("pdf"), width=70).pack(
            side="left", padx=2)
        primary_button(bar, "Excel", lambda: self._export("excel"), width=70).pack(
            side="left", padx=2)
        primary_button(bar, "CSV", lambda: self._export("csv"), width=70).pack(
            side="left", padx=2)

        self.summary_lbl = ctk.CTkLabel(self, text="", font=("Segoe UI Semibold", 14),
                                        text_color=Theme.c("accent"))
        self.summary_lbl.grid(row=2, column=0, sticky="w", pady=(6, 0))

        self.table_holder = ctk.CTkFrame(self, fg_color="transparent")
        self.table_holder.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.table_holder.grid_rowconfigure(0, weight=1)
        self.table_holder.grid_columnconfigure(0, weight=1)
        self.table = None

    def refresh(self):
        self._generate()

    def _generate(self):
        name = self.report_menu.get()
        method_name, has_period = REPORTS[name]
        method = getattr(ReportController, method_name)
        self.headers, self.rows = (method(self.period_menu.get())
                                   if has_period else method())
        # rebuild table for dynamic columns
        if self.table:
            self.table.destroy()
        widths = self._auto_widths(self.headers)
        self.table = DataTable(self.table_holder, list(zip(self.headers, widths)))
        self.table.grid(row=0, column=0, sticky="nsew")
        self.table.set_rows([[str(c) for c in r] for r in self.rows])

        # numeric summary (sum of last numeric-looking column)
        total = 0.0
        for r in self.rows:
            try:
                total += float(r[-1])
            except (ValueError, TypeError):
                total = 0.0
                break
        self.summary_lbl.configure(
            text=f"{len(self.rows)} rows" +
                 (f"  ·  Total: {total:,.2f}" if total else ""))

    @staticmethod
    def _auto_widths(headers):
        n = max(len(headers), 1)
        base = max(80, int(900 / n))
        return [base for _ in headers]

    def _export(self, fmt: str):
        if not self.rows:
            toast(self, "Nothing to export.", "warning")
            return
        title = f"{self.report_menu.get()} Report ({self.period_menu.get()})"
        name = self.report_menu.get().lower().replace(" ", "_").replace("/", "_")
        try:
            if fmt == "pdf":
                path = export_pdf(name, self.headers, self.rows, title)
            elif fmt == "excel":
                path = export_excel(name, self.headers, self.rows, title)
            else:
                path = export_csv(name, self.headers, self.rows)
            toast(self, f"Saved: {path.name}", "success")
            open_file(path)             # open it in the default application
        except Exception as exc:
            toast(self, f"Export failed: {exc}", "error")

    def _add_expense(self):
        def submit(d):
            ok, msg = ExpenseController.add(
                d.get("title", ""), d.get("category", ""), d.get("amount", 0),
                d.get("note", ""))
            if ok:
                toast(self, msg, "success")
                if self.report_menu.get() == "Expenses":
                    self._generate()
            return ok, msg

        FormDialog(self, "Add Expense", [
            {"key": "title", "label": "Title *", "value": ""},
            {"key": "category", "label": "Category", "type": "combo",
             "values": ["Rent", "Utilities", "Salary", "Supplies", "Misc"],
             "value": "Misc"},
            {"key": "amount", "label": "Amount", "value": "0"},
            {"key": "note", "label": "Note", "value": ""},
        ], submit)

    def print(self):
        self._export("pdf")
