"""
Customer Cart — premium POS register dashboard.

A retail-grade checkout screen styled after Square / Shopify / Lightspeed:
  • Large search bar (search · barcode · voice) with recent searches.
  • Modern cart item cards: thumbnail, name, SKU, qty stepper, price, discount,
    delete.
  • A beautiful summary card (Subtotal / Discount / Tax / Grand Total).
  • Colour-coded payment methods with a dominant PAY NOW action.
  • Quick-action tiles with centred icons + shortcut badges.
  • Live online-status indicators.

All actions remain wired to the shared ``cart`` store and the controllers, so
the basket stays in sync with the Sales screen.
"""
from __future__ import annotations

import os

import customtkinter as ctk

from config.settings import APP_NAME
from controllers.cart_store import cart
from controllers.customer_controller import CustomerController
from controllers.product_controller import ProductController
from controllers.sales_controller import SalesController
from utils import ui_prefs
from utils.fonts import F
from utils.helpers import money, safe_float, safe_int, set_setting
from utils.receipt import build_receipt_pdf, print_file_windows
from utils.theme import Theme
from views.components.dialogs import ConfirmDialog, FormDialog
from views.components.widgets import primary_button, ghost_button, toast

# Monogram palette for product thumbnails (consistent per-name colour).
_MONO = ["#4F7CFF", "#22C55E", "#F59E0B", "#A855F7", "#38BDF8", "#EC4899",
         "#14B8A6", "#F97316"]

# Payment methods → (icon, accent colour)
_PAYMENTS = [
    ("Cash", "💵", "#22C55E"),
    ("Card", "💳", "#4F7CFF"),
    ("UPI", "📱", "#A855F7"),
    ("Wallet", "👛", "#F59E0B"),
    ("Credit", "🏦", "#38BDF8"),
    ("Split", "🔀", "#64748B"),
    ("Gift Card", "🎁", "#EC4899"),
]


class CustomerCartView(ctk.CTkFrame):
    def __init__(self, master, app=None):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.store = cart                   # multi-ticket manager
        self.selected_id: int | None = None
        self.method = "Cash"
        self.recent: list[str] = []
        self.last_sale: dict | None = None
        self._img_refs: list = []
        self._pay_tiles: dict = {}

        self._cur_ratio = ui_prefs.get_float("cart_split", 0.60)
        self.grid_rowconfigure(0, weight=1)

        self._build_left()       # column 0
        self._build_divider()    # column 1 (draggable)
        self._build_right()      # column 2
        self._apply_ratio()
        self.apply_layout()
        self.store.subscribe(self._render)

    # ================================================================== #
    # LEFT — search + cart items
    # ================================================================== #
    def _build_left(self):
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew")
        self.left = left
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(3, weight=1)

        # --- open-sale tabs (multi-ticket) ---
        self.tabbar = ctk.CTkFrame(left, fg_color="transparent")
        self.tabbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        # --- premium search bar ---
        search = ctk.CTkFrame(left, fg_color=Theme.c("surface"), corner_radius=16,
                              border_width=1, border_color=Theme.c("border"),
                              height=64)
        search.grid(row=1, column=0, sticky="ew")
        self.search_frame = search
        search.grid_propagate(False)
        search.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(search, text="🔍", font=("Segoe UI Emoji", 18)).grid(
            row=0, column=0, padx=(18, 6), pady=14)
        self.search_entry = ctk.CTkEntry(
            search, fg_color="transparent", border_width=0, height=40,
            font=F(16),
            placeholder_text="Search products by name, code or barcode")
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_entry.bind("<KeyRelease>", self._on_search)
        self.search_entry.bind("<Return>", self._on_search_enter)
        for icon, cb in (("|||", self.focus_search), ("🎤", self._voice)):
            ctk.CTkButton(search, text=icon, width=44, height=40, corner_radius=12,
                          fg_color=Theme.c("surface_alt"),
                          hover_color=Theme.c("hover"),
                          text_color=Theme.c("text"), font=F(15),
                          command=cb).grid(row=0, column=(2 if icon == "|||" else 3),
                                           padx=(6, 18 if icon == "🎤" else 0),
                                           pady=12)

        # --- recent searches ---
        self.recent_bar = ctk.CTkFrame(left, fg_color="transparent")
        self.recent_bar.grid(row=2, column=0, sticky="ew", pady=(8, 4))

        # --- results dropdown (overlay; hidden until searching) ---
        self.results_holder = ctk.CTkScrollableFrame(
            left, fg_color=Theme.c("surface_alt"), corner_radius=14, height=240)

        # --- cart item cards ---
        self.items_holder = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.items_holder.grid(row=3, column=0, sticky="nsew", pady=(4, 0))

    # ================================================================== #
    # RIGHT — summary + payment + quick actions
    # ================================================================== #
    def _build_divider(self):
        """A thin draggable splitter between the cart and the action panel."""
        self.divider = ctk.CTkFrame(self, width=10, fg_color="transparent")
        self.divider.grid(row=0, column=1, sticky="ns")
        self.divider.grid_propagate(False)
        handle = ctk.CTkFrame(self.divider, width=4, corner_radius=2,
                              fg_color=Theme.c("border"))
        handle.place(relx=0.5, rely=0.5, anchor="center", relheight=0.28)
        for w in (self.divider, handle):
            w.configure(cursor="sb_h_double_arrow")
            w.bind("<B1-Motion>", self._drag_divider)
            w.bind("<ButtonRelease-1>", self._save_ratio)
            w.bind("<Enter>", lambda e, h=handle: h.configure(
                fg_color=Theme.c("primary")))
            w.bind("<Leave>", lambda e, h=handle: h.configure(
                fg_color=Theme.c("border")))

    def _apply_ratio(self):
        r = max(0.40, min(0.78, self._cur_ratio))
        self.grid_columnconfigure(0, weight=int(r * 1000))
        self.grid_columnconfigure(1, weight=0, minsize=12)
        self.grid_columnconfigure(2, weight=int((1 - r) * 1000))

    def _drag_divider(self, event):
        total = self.winfo_width()
        if total <= 1:
            return
        r = (event.x_root - self.winfo_rootx()) / total
        self._cur_ratio = max(0.40, min(0.78, r))
        self.grid_columnconfigure(0, weight=int(self._cur_ratio * 1000))
        self.grid_columnconfigure(2, weight=int((1 - self._cur_ratio) * 1000))

    def _save_ratio(self, _event=None):
        set_setting("cart_split", f"{self._cur_ratio:.3f}")

    def apply_layout(self):
        """Show/hide panels per saved preferences (live-updatable)."""
        if ui_prefs.get_bool("show_right_panel", True):
            self.divider.grid()
            self.right.grid()
            self._apply_ratio()
        else:
            self.divider.grid_remove()
            self.right.grid_remove()
            self.grid_columnconfigure(0, weight=1)
            self.grid_columnconfigure(1, weight=0, minsize=0)
            self.grid_columnconfigure(2, weight=0)
        if hasattr(self, "status_card"):
            if ui_prefs.get_bool("show_status", True):
                self.status_card.pack(fill="x", pady=(14, 2))
            else:
                self.status_card.pack_forget()
        self._render_recent()

    def _build_right(self):
        right = ctk.CTkScrollableFrame(self, fg_color="transparent")
        right.grid(row=0, column=2, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        self.right = right

        # --- summary card ---
        summary = ctk.CTkFrame(right, fg_color=Theme.c("surface_alt"),
                               corner_radius=18, border_width=1,
                               border_color=Theme.c("border"))
        summary.pack(fill="x", pady=(0, 14))
        head = ctk.CTkFrame(summary, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 8))
        ctk.CTkLabel(head, text="Order Summary",
                     font=F(18, True),
                     text_color=Theme.c("text")).pack(side="left")
        self.count_badge = ctk.CTkLabel(
            head, text="0 items", font=F(12, True),
            fg_color=Theme.c("glow"), corner_radius=10, text_color=Theme.c("text"),
            width=66, height=26)
        self.count_badge.pack(side="right")

        rows = ctk.CTkFrame(summary, fg_color="transparent")
        rows.pack(fill="x", padx=20, pady=(0, 6))
        rows.grid_columnconfigure(0, weight=1)
        self.lbl_sub = self._sum_row(rows, 0, "Subtotal")
        self.lbl_disc = self._sum_row(rows, 1, "Discount")
        self.lbl_tax = self._sum_row(rows, 2, "Tax")

        banner = ctk.CTkFrame(summary, fg_color=Theme.c("primary"),
                              corner_radius=14)
        banner.pack(fill="x", padx=14, pady=(8, 16))
        banner.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(banner, text="GRAND TOTAL", font=F(12, True),
                     text_color="#dbe4ff").grid(row=0, column=0, sticky="w",
                                                padx=18, pady=(12, 0))
        self.lbl_total = ctk.CTkLabel(banner, text=money(0),
                                      font=F(32, True),
                                      text_color="#ffffff")
        self.lbl_total.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 12))

        # --- payment methods ---
        ctk.CTkLabel(right, text="Payment Method",
                     font=F(15, True),
                     text_color=Theme.c("text_muted")).pack(anchor="w",
                                                            pady=(2, 6))
        pay_grid = ctk.CTkFrame(right, fg_color="transparent")
        pay_grid.pack(fill="x")
        for i in range(4):
            pay_grid.grid_columnconfigure(i, weight=1, uniform="pay")
        for idx, (name, icon, color) in enumerate(_PAYMENTS):
            tile = self._payment_tile(pay_grid, name, icon, color)
            tile.grid(row=idx // 4, column=idx % 4, padx=4, pady=4, sticky="nsew")
            self._pay_tiles[name] = (tile, color)
        self._restyle_payments()

        # --- PAY NOW (dominant) ---
        self.pay_now = ctk.CTkButton(
            right, text="⚡  PAY NOW", height=66, corner_radius=18,
            fg_color=Theme.c("accent"), hover_color=Theme.c("accent_hover"),
            text_color="#ffffff", font=F(22, True),
            command=self._payment)
        self.pay_now.pack(fill="x", pady=(12, 14))

        # --- quick actions ---
        ctk.CTkLabel(right, text="Quick Actions",
                     font=F(15, True),
                     text_color=Theme.c("text_muted")).pack(anchor="w",
                                                            pady=(2, 6))
        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.pack(fill="x")
        for i in range(4):
            actions.grid_columnconfigure(i, weight=1, uniform="qa")
        quick = [
            ("New Sale", "🆕", "F8", self._new_sale),
            ("Hold Sale", "⏸", "F9", self._save_sale),
            ("Customer", "👤", "", self._choose_customer),
            ("Discount", "％", "F2", self._apply_discount),
            ("Comment", "💬", "", self._add_comment),
            ("Refund", "↩", "", self._refund),
            ("Transfer", "🔁", "", self._transfer),
            ("Drawer", "🗄", "", self._cash_drawer),
            ("Lock", "🔒", "F7", self._lock),
            ("Void", "🗑", "", self._void),
        ]
        for idx, (cap, icon, sc, cmd) in enumerate(quick):
            kind = "red" if cap == "Void" else "default"
            t = self._action_tile(actions, cap, icon, cmd, sc, kind)
            t.grid(row=idx // 4, column=idx % 4, padx=4, pady=4, sticky="nsew")

        # --- online status row ---
        self._build_status_row(right)

    def _sum_row(self, master, row, label):
        ctk.CTkLabel(master, text=label, font=F(14),
                     text_color=Theme.c("text_muted")).grid(
            row=row, column=0, sticky="w", pady=5)
        val = ctk.CTkLabel(master, text=money(0), font=F(15, True),
                           text_color=Theme.c("text"))
        val.grid(row=row, column=1, sticky="e", pady=5)
        return val

    def _build_status_row(self, parent):
        card = ctk.CTkFrame(parent, fg_color=Theme.c("surface"), corner_radius=14,
                            border_width=1, border_color=Theme.c("border"))
        card.pack(fill="x", pady=(14, 2))
        self.status_card = card
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)
        items = [("Cloud Sync", "accent"), ("Internet", "accent"),
                 ("Printer", "warning"), ("Scanner", "accent"),
                 ("Database", "accent")]
        for i, (name, color) in enumerate(items):
            chip = ctk.CTkFrame(inner, fg_color="transparent")
            chip.grid(row=0, column=i, padx=6)
            ctk.CTkLabel(chip, text="●", text_color=Theme.c(color),
                         font=F(12)).pack(side="left")
            ctk.CTkLabel(chip, text=name, font=F(11),
                         text_color=Theme.c("text_muted")).pack(side="left",
                                                                padx=(3, 0))

    # ----- tile builders -------------------------------------------------- #
    def _hoverable(self, frame, base, hover):
        def on(_): frame.configure(fg_color=hover)
        def off(_): frame.configure(fg_color=base)
        for w in (frame, *frame.winfo_children()):
            w.bind("<Enter>", on)
            w.bind("<Leave>", off)

    def _payment_tile(self, parent, name, icon, color):
        tile = ctk.CTkFrame(parent, fg_color=Theme.c("surface_alt"),
                            corner_radius=14, border_width=1,
                            border_color=Theme.c("border"), height=78)
        tile.grid_propagate(False)
        ctk.CTkLabel(tile, text=icon, font=("Segoe UI Emoji", 20),
                     text_color=color).place(relx=0.5, rely=0.36, anchor="center")
        ctk.CTkLabel(tile, text=name, font=F(12, True),
                     text_color=Theme.c("text")).place(relx=0.5, rely=0.76,
                                                       anchor="center")
        for w in (tile, *tile.winfo_children()):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e, n=name: self._set_method(n))
        return tile

    def _set_method(self, name):
        self.method = name
        self._restyle_payments()

    def _restyle_payments(self):
        for name, (tile, color) in self._pay_tiles.items():
            active = name == self.method
            tile.configure(fg_color=color if active else Theme.c("surface_alt"),
                           border_color=color if active else Theme.c("border"))
            for child in tile.winfo_children():
                if isinstance(child, ctk.CTkLabel):
                    txt = child.cget("text")
                    if txt == name:
                        child.configure(
                            text_color="#ffffff" if active else Theme.c("text"))
                    else:  # icon
                        child.configure(
                            text_color="#ffffff" if active else color)
        if hasattr(self, "pay_now"):
            self.pay_now.configure(text=f"⚡  PAY {self.method.upper()}")

    def _action_tile(self, parent, caption, icon, command, shortcut="",
                     kind="default", height=74):
        base = Theme.c("danger") if kind == "red" else Theme.c("surface_alt")
        hover = "#c2362f" if kind == "red" else Theme.c("hover")
        fg_text = "#ffffff" if kind == "red" else Theme.c("text")
        border = Theme.c("danger") if kind == "red" else Theme.c("border")

        tile = ctk.CTkFrame(parent, fg_color=base, corner_radius=14,
                            border_width=1, border_color=border, height=height)
        tile.grid_propagate(False)
        if shortcut:
            ctk.CTkLabel(tile, text=shortcut, font=F(9),
                         fg_color=Theme.c("glow") if kind != "red" else "#7f1d1d",
                         corner_radius=6, text_color=Theme.c("text"),
                         width=28, height=16).place(relx=0.97, rely=0.10,
                                                    anchor="ne")
        ctk.CTkLabel(tile, text=icon, font=("Segoe UI Emoji", 19),
                     text_color=fg_text).place(relx=0.5, rely=0.40,
                                               anchor="center")
        ctk.CTkLabel(tile, text=caption, font=F(11),
                     text_color=fg_text).place(relx=0.5, rely=0.80,
                                               anchor="center")
        for w in (tile, *tile.winfo_children()):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e: command())
        if kind != "red":
            self._hoverable(tile, base, hover)
        return tile

    # ================================================================== #
    # Cart item cards
    # ================================================================== #
    def _thumb(self, parent, line):
        """Product image if available, else a coloured monogram badge."""
        path = getattr(line, "image_path", "")
        if path and os.path.exists(path):
            try:
                from PIL import Image
                img = ctk.CTkImage(Image.open(path), size=(52, 52))
                self._img_refs.append(img)
                return ctk.CTkLabel(parent, image=img, text="")
            except Exception:
                pass
        color = _MONO[hash(line.name) % len(_MONO)]
        return ctk.CTkLabel(parent, text=line.name[:1].upper(), width=52,
                            height=52, corner_radius=14, fg_color=color,
                            text_color="#ffffff", font=F(22, True))

    def _item_card(self, line):
        selected = line.product_id == self.selected_id
        card = ctk.CTkFrame(self.items_holder, fg_color=Theme.c("surface_alt"),
                            corner_radius=16,
                            border_width=2 if selected else 1,
                            border_color=Theme.c("primary") if selected
                            else Theme.c("border"))
        card.pack(fill="x", pady=5, padx=2)
        card.grid_columnconfigure(1, weight=1)

        self._thumb(card, line).grid(row=0, column=0, rowspan=2, padx=14, pady=12)

        ctk.CTkLabel(card, text=line.name, font=F(15, True),
                     text_color=Theme.c("text"), anchor="w").grid(
            row=0, column=1, sticky="w", pady=(12, 0))
        meta = f"SKU {line.sku}" if line.sku else "No SKU"
        if line.discount:
            meta += f"   ·   −{line.discount:g}% off"
        ctk.CTkLabel(card, text=meta, font=F(11),
                     text_color=Theme.c("text_muted"), anchor="w").grid(
            row=1, column=1, sticky="w", pady=(0, 12))

        # quantity stepper
        qty = ctk.CTkFrame(card, fg_color=Theme.c("surface"), corner_radius=12)
        qty.grid(row=0, column=2, rowspan=2, padx=8)
        ctk.CTkButton(qty, text="−", width=34, height=34, corner_radius=10,
                      fg_color="transparent", hover_color=Theme.c("hover"),
                      text_color=Theme.c("text"), font=F(18, True),
                      command=lambda: self.store.change_qty(line.product_id, -1)
                      ).pack(side="left", padx=2, pady=2)
        ctk.CTkLabel(qty, text=str(line.qty), width=36,
                     font=F(16, True),
                     text_color=Theme.c("text")).pack(side="left")
        ctk.CTkButton(qty, text="+", width=34, height=34, corner_radius=10,
                      fg_color=Theme.c("primary"),
                      hover_color=Theme.c("primary_hover"),
                      font=F(18, True),
                      command=lambda: self.store.change_qty(line.product_id, 1)
                      ).pack(side="left", padx=2, pady=2)

        price = ctk.CTkFrame(card, fg_color="transparent")
        price.grid(row=0, column=3, rowspan=2, padx=10)
        ctk.CTkLabel(price, text=money(line.total),
                     font=F(16, True),
                     text_color=Theme.c("text")).pack(anchor="e")
        ctk.CTkLabel(price, text=f"{money(line.unit_price)} ea",
                     font=F(10),
                     text_color=Theme.c("text_muted")).pack(anchor="e")

        ctk.CTkButton(card, text="🗑", width=42, height=42, corner_radius=12,
                      fg_color="transparent", hover_color=Theme.c("danger"),
                      text_color=Theme.c("text_muted"), font=F(15),
                      command=lambda: self.store.remove(line.product_id)).grid(
            row=0, column=4, rowspan=2, padx=(0, 12))

        for w in (card, *[c for c in card.winfo_children()
                          if isinstance(c, ctk.CTkLabel)]):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e, pid=line.product_id: self._select(pid))

    # ================================================================== #
    # Rendering
    # ================================================================== #
    def _render_tabs(self):
        for w in self.tabbar.winfo_children():
            w.destroy()
        sums = self.store.summaries()
        for i, s in enumerate(sums):
            active = i == self.store.active_index
            chip = ctk.CTkFrame(
                self.tabbar,
                fg_color=Theme.c("primary") if active else Theme.c("surface_alt"),
                corner_radius=12)
            chip.pack(side="left", padx=(0, 8))
            lbl = ctk.CTkLabel(
                chip, text=f"Sale {i + 1}  ·  {s['count']}",
                font=F(12, True),
                text_color="#ffffff" if active else Theme.c("text"))
            lbl.pack(side="left", padx=(14, 6), pady=8)
            if len(sums) > 1:
                ctk.CTkButton(
                    chip, text="✕", width=22, height=22, corner_radius=11,
                    fg_color="transparent", hover_color=Theme.c("danger"),
                    text_color="#ffffff" if active else Theme.c("text_muted"),
                    font=F(12),
                    command=lambda idx=i: self._close_tab(idx)).pack(
                    side="left", padx=(0, 8))
            for w in (chip, lbl):
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda e, idx=i: self._switch(idx))
        ctk.CTkButton(self.tabbar, text="＋ New sale", width=120, height=36,
                      corner_radius=12, fg_color=Theme.c("surface_alt"),
                      hover_color=Theme.c("hover"), text_color=Theme.c("text"),
                      font=F(12, True),
                      command=self._new_sale).pack(side="left")

    def _switch(self, index):
        self.selected_id = None
        self.store.switch(index)

    def _close_tab(self, index):
        self.store.close_ticket(index)

    def _render(self):
        if not self.items_holder.winfo_exists():
            return
        self._render_tabs()
        self._img_refs.clear()
        for w in self.items_holder.winfo_children():
            w.destroy()

        if self.store.is_empty():
            box = ctk.CTkFrame(self.items_holder, fg_color="transparent")
            box.pack(expand=True, fill="both", pady=90)
            ctk.CTkLabel(box, text="🛒", font=("Segoe UI Emoji", 64),
                         text_color=Theme.c("border")).pack()
            ctk.CTkLabel(box, text="No items in cart",
                         font=F(20, True),
                         text_color=Theme.c("text_muted")).pack(pady=(8, 2))
            ctk.CTkLabel(box, text="Search or scan a barcode to add products",
                         font=F(13),
                         text_color=Theme.c("text_muted")).pack()
        else:
            for ln in self.store.lines:
                self._item_card(ln)

        self._update_totals()

    def _select(self, product_id):
        self.selected_id = None if self.selected_id == product_id else product_id
        self._render()

    def _discount_amount(self, base_after_line_disc):
        return base_after_line_disc * (self.store.active.discount_pct / 100.0)

    def _update_totals(self):
        t = self.store.totals()
        order_disc = self._discount_amount(t["subtotal"] - t["discount"])
        total = max(t["grand"] - order_disc, 0)
        self.lbl_sub.configure(text=money(t["subtotal"]))
        self.lbl_disc.configure(text="-" + money(t["discount"] + order_disc))
        self.lbl_tax.configure(text=money(t["tax"]))
        self.lbl_total.configure(text=money(total))
        self.count_badge.configure(text=f"{t['count']} item(s)")

    def refresh(self):
        self._render()

    # ================================================================== #
    # Search
    # ================================================================== #
    def _render_recent(self):
        for w in self.recent_bar.winfo_children():
            w.destroy()
        if not self.recent or not ui_prefs.get_bool("show_recent", True):
            return
        ctk.CTkLabel(self.recent_bar, text="Recent:", font=F(11),
                     text_color=Theme.c("text_muted")).pack(side="left",
                                                            padx=(2, 6))
        for term in self.recent[:6]:
            ctk.CTkButton(self.recent_bar, text=term, height=28, corner_radius=14,
                          fg_color=Theme.c("surface_alt"),
                          hover_color=Theme.c("hover"), text_color=Theme.c("text"),
                          font=F(11),
                          command=lambda t=term: self._rerun(t)).pack(
                side="left", padx=3)

    def _rerun(self, term):
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, term)
        self._on_search()

    def _on_search(self, _event=None):
        term = self.search_entry.get().strip()
        if not term:
            self.results_holder.place_forget()
            return
        # Overlay dropdown anchored directly under the search bar.
        y = self.search_frame.winfo_y() + self.search_frame.winfo_height() + 4
        self.results_holder.place(x=self.search_frame.winfo_x(), y=y,
                                  width=self.search_frame.winfo_width())
        self.results_holder.lift()
        for w in self.results_holder.winfo_children():
            w.destroy()
        rows, _ = ProductController.list_products(search=term, page_size=40)
        if not rows:
            ctk.CTkLabel(self.results_holder, text="No matching products.",
                         text_color=Theme.c("text_muted")).pack(pady=14)
            return
        for p in rows:
            out = p["stock_quantity"] <= 0
            r = ctk.CTkFrame(self.results_holder, fg_color=Theme.c("surface"),
                             corner_radius=12)
            r.pack(fill="x", pady=3, padx=4)
            ctk.CTkLabel(r, text=p["name"], font=F(13, True),
                         text_color=Theme.c("text")).pack(side="left", padx=12,
                                                          pady=9)
            ctk.CTkLabel(
                r, text="Out of stock" if out else
                f"{money(p['selling_price'])} · {p['stock_quantity']} left",
                font=F(11),
                text_color=Theme.c("danger") if out else Theme.c("text_muted")
            ).pack(side="left", padx=4)
            primary_button(r, "Add", lambda prod=p: self._add(prod),
                           width=70).pack(side="right", padx=8)

    def _on_search_enter(self, _event=None):
        term = self.search_entry.get().strip()
        if not term:
            return
        product = ProductController.get_by_barcode(term)
        if not product:
            rows, _ = ProductController.list_products(search=term, page_size=1)
            product = rows[0] if rows else None
        if not product:
            toast(self, f"No product matches “{term}”.", "warning")
            return
        self._add(product)

    def _add(self, product):
        ok, msg = self.store.add_product(product)
        toast(self, msg, "success" if ok else "warning")
        if ok:
            term = self.search_entry.get().strip()
            if term and term not in self.recent:
                self.recent.insert(0, term)
                self._render_recent()
            self.search_entry.delete(0, "end")
            self.results_holder.place_forget()

    def focus_search(self):
        self.search_entry.focus()

    def _voice(self):
        toast(self, "Voice search needs a microphone service (not configured).",
              "info")

    # ================================================================== #
    # Item / order actions
    # ================================================================== #
    def _delete_selected(self):
        if not self.selected_id:
            toast(self, "Tap an item to select it first.", "warning")
            return
        self.store.remove(self.selected_id)
        self.selected_id = None

    def _edit_quantity(self):
        if not self.selected_id:
            toast(self, "Tap an item to select it first.", "warning")
            return
        line = next((l for l in self.store.lines
                     if l.product_id == self.selected_id), None)
        if not line:
            return

        def submit(d):
            qty = safe_int(d.get("qty"))
            if qty <= 0:
                return False, "Quantity must be at least 1."
            self.store.change_qty(self.selected_id, qty - line.qty)
            return True, ""

        FormDialog(self, f"Quantity — {line.name}",
                   [{"key": "qty", "label": "Quantity", "value": str(line.qty)}],
                   submit)

    def _new_sale(self):
        # Open a brand-new ticket alongside the current one(s).
        self.selected_id = None
        self.store.new_ticket()

    def _void(self):
        if self.store.is_empty() and self.store.count() == 1:
            return
        ConfirmDialog(self, "Void order", "Discard this sale?",
                      self._discard_active)

    def _discard_active(self):
        self.selected_id = None
        if self.store.count() > 1:
            self.store.close_ticket(self.store.active_index)
        else:
            self.store.clear()

    def _apply_discount(self):
        def submit(d):
            pct = safe_float(d.get("pct"))
            if pct < 0 or pct > 100:
                return False, "Enter 0–100."
            self.store.active.discount_pct = pct
            self._update_totals()
            toast(self, f"{pct:g}% discount applied.", "success")
            return True, ""

        FormDialog(self, "Order Discount",
                   [{"key": "pct", "label": "Discount %",
                     "value": str(self.store.active.discount_pct)}], submit)

    def _add_comment(self):
        def submit(d):
            self.store.active.note = d.get("note", "")
            toast(self, "Comment saved.", "success")
            return True, ""

        FormDialog(self, "Order Comment",
                   [{"key": "note", "label": "Comment",
                     "value": self.store.active.note}], submit)

    def _choose_customer(self):
        customers = CustomerController.list_customers()
        names = [c["name"] for c in customers] or ["Walk-in"]
        lookup = {c["name"]: c["id"] for c in customers}

        def submit(d):
            name = d.get("customer", "Walk-in")
            self.store.active.customer_name = name
            self.store.active.customer_id = lookup.get(name)
            toast(self, f"Customer: {name}", "success")
            return True, ""

        FormDialog(self, "Select Customer", [
            {"key": "customer", "label": "Customer", "type": "combo",
             "values": names,
             "value": self.store.active.customer_name}], submit)

    def _save_sale(self):
        if self.store.is_empty():
            return
        ok, msg, _ = SalesController.checkout(
            self.store.lines, self.store.active.customer_id, "Cash", 0,
            status="held", note=self.store.active.note)
        toast(self, msg, "success" if ok else "error")
        if ok:
            self._discard_active()

    def _refund(self):
        toast(self, "Refunds are processed from Reports → Sales history.", "info")

    def _transfer(self):
        toast(self, "Transfer between registers is not configured.", "info")

    def _cash_drawer(self):
        toast(self, "No cash drawer hardware connected.", "info")

    def _lock(self):
        if self.app and hasattr(self.app, "_logout"):
            self.app._logout()
        else:
            toast(self, "Locked.", "info")

    # ================================================================== #
    # Billing / payment
    # ================================================================== #
    def _payment(self):
        self._pay(self.method)

    def _pay(self, method):
        """Open the billing dialog for tender / change / split handling."""
        if self.store.is_empty():
            toast(self, "Add items before payment.", "warning")
            return
        from views.components.billing_dialog import BillingDialog
        t = self.store.totals()
        order_disc = self._discount_amount(t["subtotal"] - t["discount"])
        context = {
            "lines": self.store.lines,
            "customer_id": self.store.active.customer_id,
            "customer_name": self.store.active.customer_name,
            "note": self.store.active.note,
            "items": t["count"],
            "subtotal": t["subtotal"],
            "tax": t["tax"],
            "discount": t["discount"] + order_disc,
            "extra_discount": order_disc,
            "total": max(t["grand"] - order_disc, 0),
        }
        BillingDialog(self, context, preselect=method, on_complete=self._on_billed)

    def _on_billed(self, sale):
        # Billing dialog already handled the receipt chooser; just close the
        # ticket out and keep any other open sales.
        self.last_sale = sale
        self._discard_active()
        toast(self, f"Sale {sale['invoice_no']} completed.", "success")

    def _show_receipt(self, sale):
        """Itemized, thermal-style receipt preview with print / email."""
        from utils.helpers import get_setting

        def do_print():
            path = build_receipt_pdf(sale, sale["items"])
            if path and print_file_windows(path):
                toast(self, "Sent to printer.", "success")
            else:
                toast(self, "Receipt saved to /receipts.", "info")

        win = ctk.CTkToplevel(self)
        win.title(f"Receipt {sale['invoice_no']}")
        win.geometry("380x620")
        win.configure(fg_color=Theme.c("bg"))
        win.grab_set()

        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", pady=(16, 4))
        ctk.CTkLabel(head, text="✅  Payment Successful", font=F(18, True),
                     text_color=Theme.c("accent")).pack()

        paper = ctk.CTkScrollableFrame(win, fg_color=Theme.c("surface"),
                                       corner_radius=14)
        paper.pack(fill="both", expand=True, padx=16, pady=10)

        def ln(text, font=None, color=None, anchor="center"):
            ctk.CTkLabel(paper, text=text, font=font or F(12),
                         text_color=color or Theme.c("text"),
                         anchor=anchor, justify="left").pack(
                fill="x", padx=14, pady=1)

        ln(get_setting("business_name", "Nova Retail"), F(16, True))
        ln(get_setting("address", ""), F(10), Theme.c("text_muted"))
        ln(f"GST: {get_setting('gst_number', '')}", F(10), Theme.c("text_muted"))
        ln("─" * 40, color=Theme.c("border"))
        ln(f"Invoice : {sale['invoice_no']}", anchor="w")
        ln(f"Date    : {sale['date']}", anchor="w")
        ln(f"Cashier : {sale['cashier']}", anchor="w")
        ln(f"Customer: {sale['customer']}", anchor="w")
        ln(f"Payment : {sale['payment_method']}", anchor="w")
        ln("─" * 40, color=Theme.c("border"))
        for it in sale["items"]:
            ln(it["name"], F(12, True), anchor="w")
            ln(f"   {it['qty']} × {money(it['unit_price'])}"
               f"{'':>6}{money(it['line_total'])}", F(11),
               Theme.c("text_muted"), anchor="w")
        ln("─" * 40, color=Theme.c("border"))
        for label, key in (("Subtotal", "subtotal"), ("Discount", "discount_total"),
                           ("Tax", "tax_total")):
            ln(f"{label:<28}{money(sale.get(key, 0))}", anchor="w")
        ln(f"{'TOTAL':<26}{money(sale['grand_total'])}", F(15, True), anchor="w")
        ln(f"{'Paid':<28}{money(sale['paid_amount'])}", anchor="w")
        ln(f"{'Change':<28}{money(sale['change_amount'])}", anchor="w")
        ln("─" * 40, color=Theme.c("border"))
        ln(get_setting("invoice_footer", "Thank you!"), F(12, True))

        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill="x", padx=16, pady=(0, 14))
        primary_button(btns, "🖨  Print", do_print, width=120, height=44).pack(
            side="left", expand=True, padx=4)
        ghost_button(btns, "✉  Email",
                     lambda: toast(self, "Email receipt needs SMTP setup.", "info"),
                     width=120, height=44).pack(side="left", expand=True, padx=4)
        ghost_button(btns, "Close", win.destroy, width=100, height=44).pack(
            side="left", expand=True, padx=4)
