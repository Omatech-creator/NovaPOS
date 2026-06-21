"""
Main application shell: sidebar + topbar + swappable content area.

Handles navigation (permission-filtered), theme toggle, keyboard shortcuts and
idle session timeout. Each module view is lazily instantiated on first visit.
"""
from __future__ import annotations

import customtkinter as ctk

from config.settings import APP_NAME
from controllers.auth_controller import AuthController, Session
from utils.fonts import F
from utils.helpers import get_setting, safe_int
from utils.theme import Theme
from views.components.widgets import toast

# Nav definition: key, label, icon, module-permission
NAV_ITEMS = [
    ("dashboard", "Dashboard", "📊", "dashboard", "F1"),
    ("sales", "Sales / POS", "🛒", "sales", "F2"),
    ("cart", "Customer Cart", "🛍️", "cart", ""),
    ("products", "Products", "📦", "products", "F3"),
    ("customers", "Customers", "👥", "customers", "F4"),
    ("suppliers", "Suppliers", "🚚", "suppliers", "F5"),
    ("inventory", "Inventory", "📋", "inventory", ""),
    ("reports", "Reports", "📈", "reports", "F6"),
    ("settings", "Settings", "⚙️", "settings", ""),
]


class MainWindow(ctk.CTkFrame):
    def __init__(self, master, on_logout):
        super().__init__(master, fg_color=Theme.c("bg"))
        self.on_logout = on_logout
        self.views: dict = {}
        self.nav_buttons: dict = {}
        self.active_key: str | None = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_sidebar()
        self._build_topbar()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=1, column=1, sticky="nsew", padx=18, pady=(0, 18))
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self._bind_shortcuts()
        self._schedule_timeout_check()
        # Land on the customer-facing cart first; fall back to dashboard.
        self.navigate("cart" if Session.can("cart") else "dashboard")

    # ----- sidebar -------------------------------------------------------- #
    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, fg_color=Theme.c("sidebar"), corner_radius=0,
                           width=216)
        bar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        bar.grid_propagate(False)

        # --- store logo ---
        head = ctk.CTkFrame(bar, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(22, 20))
        ctk.CTkLabel(head, text="🛒", font=("Segoe UI Emoji", 20), width=42,
                     height=42, corner_radius=13, fg_color=Theme.c("primary"),
                     text_color="#ffffff").pack(side="left")
        brand = ctk.CTkFrame(head, fg_color="transparent")
        brand.pack(side="left", padx=10)
        ctk.CTkLabel(brand, text=APP_NAME, font=F(19, True),
                     text_color=Theme.c("text")).pack(anchor="w")
        ctk.CTkLabel(brand, text="POS Terminal", font=F(10),
                     text_color=Theme.c("text_muted")).pack(anchor="w")

        # --- nav items (with active glow + left indicator) ---
        for key, label, icon, perm, shortcut in NAV_ITEMS:
            if not Session.can(perm):
                continue
            item = ctk.CTkFrame(bar, fg_color="transparent", height=46)
            item.pack(fill="x", padx=10, pady=2)
            item.pack_propagate(False)
            indicator = ctk.CTkFrame(item, width=4, corner_radius=3,
                                     fg_color="transparent")
            indicator.pack(side="left", fill="y", padx=(0, 6), pady=9)
            btn = ctk.CTkButton(
                item, text=f"  {icon}   {label}", anchor="w", height=46,
                corner_radius=12, fg_color="transparent",
                hover_color=Theme.c("hover"), text_color=Theme.c("text_muted"),
                font=F(15),
                command=lambda k=key: self.navigate(k))
            btn.pack(side="left", fill="both", expand=True)
            self.nav_buttons[key] = (item, indicator, btn)

        ctk.CTkFrame(bar, fg_color="transparent").pack(fill="both", expand=True)

        # --- user profile (bottom) ---
        prof = ctk.CTkFrame(bar, fg_color=Theme.c("surface"), corner_radius=14)
        prof.pack(fill="x", padx=12, pady=12)
        prof.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(prof, text=(Session.full_name or "U")[:1].upper(),
                     width=38, height=38, corner_radius=19,
                     fg_color=Theme.c("primary"), text_color="#ffffff",
                     font=F(16, True)).grid(
            row=0, column=0, rowspan=2, padx=(10, 8), pady=10)
        ctk.CTkLabel(prof, text=Session.full_name, font=F(13, True),
                     text_color=Theme.c("text"), anchor="w").grid(
            row=0, column=1, sticky="sw", pady=(10, 0))
        ctk.CTkLabel(prof, text=Session.role, font=F(11),
                     text_color=Theme.c("text_muted"), anchor="w").grid(
            row=1, column=1, sticky="nw", pady=(0, 10))
        ctk.CTkButton(prof, text="⎋", width=34, height=34, corner_radius=10,
                      fg_color="transparent", hover_color=Theme.c("danger"),
                      text_color=Theme.c("text_muted"),
                      font=F(18), command=self._logout).grid(
            row=0, column=2, rowspan=2, padx=(0, 8))

    # ----- topbar / header ----------------------------------------------- #
    def _build_topbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent", height=78)
        bar.grid(row=0, column=1, sticky="ew", padx=20, pady=(16, 6))
        bar.grid_columnconfigure(1, weight=1)

        titlebox = ctk.CTkFrame(bar, fg_color="transparent")
        titlebox.grid(row=0, column=0, sticky="w")
        self.page_title = ctk.CTkLabel(titlebox, text="Dashboard",
                                       font=F(26, True),
                                       text_color=Theme.c("text"))
        self.page_title.pack(anchor="w")
        store = get_setting("business_name", "Nova Retail")
        self.subtitle = ctk.CTkLabel(
            titlebox, text=f"{store}   ·   {Session.full_name} ({Session.role})",
            font=F(12), text_color=Theme.c("text_muted"))
        self.subtitle.pack(anchor="w", pady=(2, 0))

        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.grid(row=0, column=2, sticky="e")

        # status indicators
        self._build_status_chips(right)

        # shift status
        ctk.CTkLabel(right, text="● Shift Open", font=F(12, True),
                     text_color=Theme.c("accent")).pack(side="left", padx=10)

        # live clock card
        clock = ctk.CTkFrame(right, fg_color=Theme.c("surface"), corner_radius=12,
                             border_width=1, border_color=Theme.c("border"))
        clock.pack(side="left", padx=8)
        self.time_lbl = ctk.CTkLabel(clock, text="--:--:--",
                                     font=F(15, True),
                                     text_color=Theme.c("text"))
        self.time_lbl.pack(padx=14, pady=(7, 0))
        self.date_lbl = ctk.CTkLabel(clock, text="", font=F(10),
                                     text_color=Theme.c("text_muted"))
        self.date_lbl.pack(padx=14, pady=(0, 7))

        ctk.CTkButton(right, text="🔔", width=44, height=44, corner_radius=22,
                      fg_color=Theme.c("surface"), hover_color=Theme.c("hover"),
                      command=self._show_notifications).pack(side="left", padx=6)
        ctk.CTkButton(right, text="🖥", width=44, height=44, corner_radius=22,
                      fg_color=Theme.c("surface"), hover_color=Theme.c("hover"),
                      command=self._open_display).pack(side="left", padx=6)
        self.theme_btn = ctk.CTkButton(
            right, text="🌙" if Theme.mode == "dark" else "☀️", width=44,
            height=44, corner_radius=22, fg_color=Theme.c("surface"),
            hover_color=Theme.c("hover"), command=self._toggle_theme)
        self.theme_btn.pack(side="left", padx=6)

        self._tick_clock()

    def _build_status_chips(self, parent):
        """Small colored indicators: cloud, internet, printer, scanner, db."""
        card = ctk.CTkFrame(parent, fg_color=Theme.c("surface"), corner_radius=12,
                            border_width=1, border_color=Theme.c("border"))
        card.pack(side="left", padx=(0, 10))
        statuses = [("☁", "Cloud", "accent"), ("🌐", "Net", "accent"),
                    ("🖨", "Printer", "warning"), ("📷", "Scanner", "accent"),
                    ("🗄", "DB", "accent")]
        for icon, name, color in statuses:
            chip = ctk.CTkFrame(card, fg_color="transparent")
            chip.pack(side="left", padx=8, pady=8)
            ctk.CTkLabel(chip, text=icon, font=("Segoe UI Emoji", 13)).pack(
                side="left")
            ctk.CTkLabel(chip, text="●", font=F(11),
                         text_color=Theme.c(color)).pack(side="left", padx=(3, 0))

    def _tick_clock(self):
        from datetime import datetime
        if not self.time_lbl.winfo_exists():
            return
        now = datetime.now()
        self.time_lbl.configure(text=now.strftime("%I:%M:%S %p"))
        self.date_lbl.configure(text=now.strftime("%a, %d %b %Y"))
        self.after(1000, self._tick_clock)

    def _open_display(self):
        from views.components.dialogs import DisplayDialog
        DisplayDialog(self, cart_view=self.views.get("cart"))

    def _show_notifications(self):
        from controllers.inventory_controller import InventoryController
        low = InventoryController.low_stock()
        exp = InventoryController.expiring(30)
        win = ctk.CTkToplevel(self)
        win.title("Notifications")
        win.geometry("380x420")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()
        ctk.CTkLabel(win, text="🔔  Notifications",
                     font=F(18, True),
                     text_color=Theme.c("text")).pack(anchor="w", padx=18,
                                                      pady=(16, 8))
        holder = ctk.CTkScrollableFrame(win, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=12, pady=8)
        alerts = ([("⚠️", f"Low stock: {x['name']} ({x['stock']} left)",
                    "warning") for x in low] +
                  [("⏰", f"Expiring soon: {x['name']}", "danger") for x in exp])
        if not alerts:
            ctk.CTkLabel(holder, text="✅ All good — no alerts.",
                         text_color=Theme.c("accent")).pack(pady=20)
        for icon, text, color in alerts[:40]:
            row = ctk.CTkFrame(holder, fg_color=Theme.c("surface"),
                               corner_radius=10)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=f"{icon}  {text}", text_color=Theme.c("text"),
                         font=F(12), anchor="w").pack(
                side="left", padx=12, pady=10)

    # ----- navigation ----------------------------------------------------- #
    def navigate(self, key: str):
        # permission guard
        perm = next((p for k, _, _, p, _ in NAV_ITEMS if k == key), key)
        if not Session.can(perm):
            toast(self, "You don't have access to this module.", "warning")
            return
        Session.touch()

        if key not in self.views:
            self.views[key] = self._create_view(key)

        for child in self.content.winfo_children():
            child.grid_forget()
        view = self.views[key]
        view.grid(row=0, column=0, sticky="nsew")
        if hasattr(view, "refresh"):
            try:
                view.refresh()
            except Exception as exc:    # never let a refresh crash navigation
                toast(self, f"Load error: {exc}", "error")

        # highlight active nav — glowing background + left indicator bar
        for k, (item, indicator, btn) in self.nav_buttons.items():
            active = k == key
            indicator.configure(
                fg_color=Theme.c("primary") if active else "transparent")
            btn.configure(
                fg_color=Theme.c("glow") if active else "transparent",
                text_color=Theme.c("text") if active else Theme.c("text_muted"))
        label = next((l for k, l, *_ in NAV_ITEMS if k == key), key.title())
        self.page_title.configure(text=label)
        self.active_key = key

    def _create_view(self, key: str):
        # lazy imports to keep startup fast and avoid circular deps
        if key == "dashboard":
            from views.dashboard_view import DashboardView
            return DashboardView(self.content)
        if key == "sales":
            from views.sales_view import SalesView
            return SalesView(self.content)
        if key == "cart":
            from views.customer_cart_view import CustomerCartView
            return CustomerCartView(self.content, app=self)
        if key == "products":
            from views.products_view import ProductsView
            return ProductsView(self.content)
        if key == "customers":
            from views.customers_view import CustomersView
            return CustomersView(self.content)
        if key == "suppliers":
            from views.suppliers_view import SuppliersView
            return SuppliersView(self.content)
        if key == "inventory":
            from views.inventory_view import InventoryView
            return InventoryView(self.content)
        if key == "reports":
            from views.reports_view import ReportsView
            return ReportsView(self.content)
        if key == "settings":
            from views.settings_view import SettingsView
            return SettingsView(self.content, on_theme_change=self._refresh_after_theme)
        return ctk.CTkLabel(self.content, text="Not implemented")

    # ----- theme ---------------------------------------------------------- #
    def _toggle_theme(self):
        Theme.toggle()
        from utils.helpers import set_setting
        set_setting("theme", Theme.mode)
        self._refresh_after_theme()

    def _refresh_after_theme(self):
        toast(self, "Theme applied. Restart for full effect.", "info")

    # ----- shortcuts ------------------------------------------------------ #
    def _bind_shortcuts(self):
        top = self.winfo_toplevel()
        mapping = {"<F1>": "dashboard", "<F2>": "sales", "<F3>": "products",
                   "<F4>": "customers", "<F5>": "suppliers", "<F6>": "reports"}
        for seq, key in mapping.items():
            top.bind(seq, lambda e, k=key: self.navigate(k))
        top.bind("<Control-f>", lambda e: self._focus_search())
        top.bind("<Control-p>", lambda e: self._delegate("print"))
        top.bind("<Control-s>", lambda e: self._delegate("save"))

    def _focus_search(self):
        view = self.views.get(self.active_key)
        if view and hasattr(view, "focus_search"):
            view.focus_search()

    def _delegate(self, action: str):
        view = self.views.get(self.active_key)
        if view and hasattr(view, action):
            getattr(view, action)()

    # ----- session timeout ------------------------------------------------ #
    def _schedule_timeout_check(self):
        timeout = safe_int(get_setting("session_timeout_min", "30"), 30)
        if Session.is_idle(timeout):
            toast(self, "Session timed out. Please log in again.", "warning")
            self._logout()
            return
        self.after(30_000, self._schedule_timeout_check)

    def _logout(self):
        AuthController.log("logout", "User logged out")
        Session.logout()
        self.on_logout()
