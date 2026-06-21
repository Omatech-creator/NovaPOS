"""
Dashboard: KPI tiles, a lightweight native sales/profit chart, recent sales
and top selling products.

The chart is drawn on a plain tkinter Canvas (no Matplotlib/numpy) to keep the
app small and portable.
"""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from controllers.dashboard_controller import DashboardController
from utils.helpers import money
from utils.theme import Theme
from views.components.widgets import Card, SectionTitle, StatCard


class DashboardView(ctk.CTkScrollableFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self._chart_canvas = None
        self.cards: dict = {}
        self._build()

    def _build(self):
        # KPI grid
        self.kpi_wrap = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_wrap.pack(fill="x", pady=(0, 16))
        for i in range(4):
            self.kpi_wrap.grid_columnconfigure(i, weight=1, uniform="kpi")

        specs = [
            ("today_sales", "Today's Sales", "💵", Theme.c("primary")),
            ("today_profit", "Today's Profit", "📈", Theme.c("accent")),
            ("week_sales", "Weekly Sales", "🗓️", "#8b5cf6"),
            ("month_sales", "Monthly Sales", "📅", "#0ea5e9"),
            ("total_products", "Total Products", "📦", "#f59e0b"),
            ("low_stock", "Low Stock", "⚠️", Theme.c("danger")),
            ("customers", "Customers", "👥", "#14b8a6"),
            ("suppliers", "Suppliers", "🚚", "#ec4899"),
        ]
        for idx, (key, title, icon, color) in enumerate(specs):
            card = StatCard(self.kpi_wrap, title, "—", icon, color)
            card.grid(row=idx // 4, column=idx % 4, padx=6, pady=6, sticky="nsew")
            self.cards[key] = card

        # Chart card
        chart_card = Card(self)
        chart_card.pack(fill="x", pady=(0, 16))
        SectionTitle(chart_card, "Sales & Profit — last 14 days").pack(
            anchor="w", padx=18, pady=(16, 4))
        self.chart_holder = ctk.CTkFrame(chart_card, fg_color="transparent",
                                         height=300)
        self.chart_holder.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # Bottom row: recent sales + top products
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="both", expand=True)
        bottom.grid_columnconfigure(0, weight=1)
        bottom.grid_columnconfigure(1, weight=1)

        self.recent_card = Card(bottom)
        self.recent_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        SectionTitle(self.recent_card, "Recent Sales").pack(
            anchor="w", padx=18, pady=(16, 8))
        self.recent_holder = ctk.CTkFrame(self.recent_card, fg_color="transparent")
        self.recent_holder.pack(fill="both", expand=True, padx=12, pady=(0, 14))

        self.top_card = Card(bottom)
        self.top_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        SectionTitle(self.top_card, "Top Selling Products").pack(
            anchor="w", padx=18, pady=(16, 8))
        self.top_holder = ctk.CTkFrame(self.top_card, fg_color="transparent")
        self.top_holder.pack(fill="both", expand=True, padx=12, pady=(0, 14))

    def refresh(self):
        s = DashboardController.summary()
        self.cards["today_sales"].set_value(money(s["today_sales"]))
        self.cards["today_profit"].set_value(money(s["today_profit"]))
        self.cards["week_sales"].set_value(money(s["week_sales"]))
        self.cards["month_sales"].set_value(money(s["month_sales"]))
        self.cards["total_products"].set_value(str(s["total_products"]))
        self.cards["low_stock"].set_value(str(s["low_stock"]))
        self.cards["customers"].set_value(str(s["customers"]))
        self.cards["suppliers"].set_value(str(s["suppliers"]))

        self._draw_chart()
        self._fill_recent()
        self._fill_top()

    # ----- chart (native tkinter Canvas — no heavy deps) ------------------ #
    def _draw_chart(self):
        self._chart_data = DashboardController.sales_trend(14)
        if self._chart_canvas:
            self._chart_canvas.destroy()
        cv = tk.Canvas(self.chart_holder, height=280, highlightthickness=0,
                       bg=Theme.c("surface"), bd=0)
        cv.pack(fill="both", expand=True)
        self._chart_canvas = cv
        cv.bind("<Configure>", lambda e: self._render_chart())
        self.after(60, self._render_chart)

    def _render_chart(self):
        cv = self._chart_canvas
        if not cv or not cv.winfo_exists():
            return
        labels, sales, profit = self._chart_data
        cv.delete("all")
        w = cv.winfo_width() or 800
        h = cv.winfo_height() or 280
        pad_l, pad_r, pad_t, pad_b = 52, 16, 26, 30
        pw, ph = max(w - pad_l - pad_r, 10), max(h - pad_t - pad_b, 10)
        mx = max(max(sales, default=0), max(profit, default=0), 1)
        grid, muted = Theme.c("border"), Theme.c("text_muted")
        primary, accent = Theme.c("primary"), Theme.c("accent")
        n = len(labels)

        # horizontal gridlines + y-axis labels
        for i in range(5):
            y = pad_t + ph * i / 4
            cv.create_line(pad_l, y, w - pad_r, y, fill=grid)
            cv.create_text(pad_l - 8, y, text=f"{mx * (1 - i / 4):,.0f}",
                           anchor="e", fill=muted, font=("Segoe UI", 8))

        def X(i):
            return pad_l + (pw * i / (n - 1) if n > 1 else pw / 2)

        def Y(v):
            return pad_t + ph * (1 - v / mx)

        # x labels (sparse)
        step = max(1, n // 7)
        for i in range(0, n, step):
            cv.create_text(X(i), h - pad_b + 14, text=labels[i], fill=muted,
                           font=("Segoe UI", 8))

        sales_pts = [(X(i), Y(v)) for i, v in enumerate(sales)]
        profit_pts = [(X(i), Y(v)) for i, v in enumerate(profit)]

        # filled area under sales
        if len(sales_pts) > 1:
            area = [pad_l, pad_t + ph]
            for x, y in sales_pts:
                area += [x, y]
            area += [X(n - 1), pad_t + ph]
            cv.create_polygon(area, fill=Theme.c("glow"), outline="")

        def polyline(points, color):
            if len(points) > 1:
                flat = [c for xy in points for c in xy]
                cv.create_line(*flat, fill=color, width=3, smooth=True)
            for x, y in points:
                cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color,
                               outline=Theme.c("surface"))

        polyline(sales_pts, primary)
        polyline(profit_pts, accent)

        # legend
        cv.create_line(pad_l, 12, pad_l + 18, 12, fill=primary, width=3)
        cv.create_text(pad_l + 24, 12, text="Sales", anchor="w", fill=muted,
                       font=("Segoe UI", 9))
        cv.create_line(pad_l + 80, 12, pad_l + 98, 12, fill=accent, width=3)
        cv.create_text(pad_l + 104, 12, text="Profit", anchor="w", fill=muted,
                       font=("Segoe UI", 9))

    # ----- lists ---------------------------------------------------------- #
    def _fill_recent(self):
        for w in self.recent_holder.winfo_children():
            w.destroy()
        rows = DashboardController.recent_sales(8)
        if not rows:
            ctk.CTkLabel(self.recent_holder, text="No sales yet.",
                         text_color=Theme.c("text_muted")).pack(pady=20)
        for r in rows:
            line = ctk.CTkFrame(self.recent_holder, fg_color=Theme.c("surface_alt"),
                                corner_radius=10)
            line.pack(fill="x", pady=3)
            ctk.CTkLabel(line, text=f"🧾 {r['invoice_no']}",
                         font=("Segoe UI", 12), text_color=Theme.c("text")).pack(
                side="left", padx=12, pady=8)
            ctk.CTkLabel(line, text=money(r["total"]),
                         font=("Segoe UI Semibold", 12),
                         text_color=Theme.c("accent")).pack(side="right",
                                                            padx=12)
            ctk.CTkLabel(line, text=r["date"], font=("Segoe UI", 11),
                         text_color=Theme.c("text_muted")).pack(side="right",
                                                                padx=6)

    def _fill_top(self):
        for w in self.top_holder.winfo_children():
            w.destroy()
        rows = DashboardController.top_products(6)
        if not rows:
            ctk.CTkLabel(self.top_holder, text="No data yet.",
                         text_color=Theme.c("text_muted")).pack(pady=20)
        for i, r in enumerate(rows, 1):
            line = ctk.CTkFrame(self.top_holder, fg_color=Theme.c("surface_alt"),
                                corner_radius=10)
            line.pack(fill="x", pady=3)
            ctk.CTkLabel(line, text=f"{i}.  {r['name']}", font=("Segoe UI", 12),
                         text_color=Theme.c("text")).pack(side="left", padx=12,
                                                          pady=8)
            ctk.CTkLabel(line, text=f"{r['qty']} sold", font=("Segoe UI", 11),
                         text_color=Theme.c("text_muted")).pack(side="right",
                                                                padx=12)
