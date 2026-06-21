"""
Reusable UI components built on CustomTkinter.

Keeping these here means every screen shares the same look — rounded cards,
stat tiles, section headers, toasts and a simple paginated table.
"""
from __future__ import annotations

import customtkinter as ctk

from utils.theme import Theme


class Card(ctk.CTkFrame):
    """A rounded surface container with soft padding."""

    def __init__(self, master, **kwargs):
        kwargs.setdefault("corner_radius", 16)
        kwargs.setdefault("fg_color", Theme.c("surface"))
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", Theme.c("border"))
        super().__init__(master, **kwargs)


class StatCard(ctk.CTkFrame):
    """Dashboard KPI tile: icon glyph, title, big value, optional sub-text."""

    def __init__(self, master, title: str, value: str, icon: str = "📊",
                 accent: str | None = None, sub: str = ""):
        super().__init__(master, corner_radius=16, fg_color=Theme.c("surface"),
                         border_width=1, border_color=Theme.c("border"))
        accent = accent or Theme.c("primary")
        self.grid_columnconfigure(1, weight=1)

        badge = ctk.CTkLabel(self, text=icon, font=("Segoe UI Emoji", 26),
                             width=54, height=54, corner_radius=14,
                             fg_color=accent, text_color="#ffffff")
        badge.grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=16)

        ctk.CTkLabel(self, text=title, font=("Segoe UI", 12),
                     text_color=Theme.c("text_muted")).grid(
            row=0, column=1, sticky="sw", padx=(0, 16), pady=(18, 0))
        self.value_lbl = ctk.CTkLabel(self, text=value,
                                      font=("Segoe UI Semibold", 24),
                                      text_color=Theme.c("text"))
        self.value_lbl.grid(row=1, column=1, sticky="nw", padx=(0, 16), pady=(0, 14))
        if sub:
            ctk.CTkLabel(self, text=sub, font=("Segoe UI", 10),
                         text_color=Theme.c("text_muted")).grid(
                row=2, column=1, sticky="nw", padx=(0, 16), pady=(0, 10))

    def set_value(self, value: str):
        self.value_lbl.configure(text=value)


class SectionTitle(ctk.CTkLabel):
    def __init__(self, master, text: str):
        super().__init__(master, text=text, font=("Segoe UI Semibold", 18),
                         text_color=Theme.c("text"), anchor="w")


def primary_button(master, text, command, width=130, **kw):
    kw.setdefault("height", 38)
    return ctk.CTkButton(master, text=text, command=command, width=width,
                         corner_radius=10, fg_color=Theme.c("primary"),
                         hover_color=Theme.c("primary_hover"),
                         font=("Segoe UI Semibold", 13), **kw)


def ghost_button(master, text, command, width=120, color=None, **kw):
    color = color or Theme.c("surface_alt")
    kw.setdefault("height", 38)
    return ctk.CTkButton(master, text=text, command=command, width=width,
                         corner_radius=10, fg_color=color,
                         hover_color=Theme.c("border"),
                         text_color=Theme.c("text"),
                         font=("Segoe UI", 13), **kw)


def danger_button(master, text, command, width=120, **kw):
    kw.setdefault("height", 38)
    return ctk.CTkButton(master, text=text, command=command, width=width,
                         corner_radius=10, fg_color=Theme.c("danger"),
                         hover_color="#c2362f", font=("Segoe UI Semibold", 13), **kw)


class Toast(ctk.CTkToplevel):
    """A small auto-dismissing notification in the corner."""

    def __init__(self, master, message: str, kind: str = "info"):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        color = {"info": Theme.c("primary"), "success": Theme.c("accent"),
                 "error": Theme.c("danger"), "warning": Theme.c("warning")}.get(
                     kind, Theme.c("primary"))
        frame = ctk.CTkFrame(self, corner_radius=12, fg_color=color)
        frame.pack(fill="both", expand=True)
        ctk.CTkLabel(frame, text=message, text_color="#ffffff",
                     font=("Segoe UI Semibold", 12),
                     wraplength=300).pack(padx=18, pady=12)
        self.update_idletasks()
        try:
            x = master.winfo_rootx() + master.winfo_width() - self.winfo_width() - 30
            y = master.winfo_rooty() + master.winfo_height() - self.winfo_height() - 30
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass
        self.after(2600, self.destroy)


def toast(master, message, kind="info"):
    try:
        Toast(master.winfo_toplevel(), message, kind)
    except Exception:
        print(f"[{kind}] {message}")


class DataTable(ctk.CTkScrollableFrame):
    """
    Lightweight table built from labels (keeps the modern themed look that
    ttk.Treeview cannot easily provide). Supports row click callbacks.
    """

    def __init__(self, master, columns: list[tuple[str, int]],
                 on_row_click=None, **kw):
        kw.setdefault("fg_color", "transparent")
        super().__init__(master, **kw)
        self.columns = columns
        self.on_row_click = on_row_click
        self._build_header()

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color=Theme.c("surface_alt"),
                              corner_radius=10, height=40)
        header.pack(fill="x", pady=(0, 6))
        for i, (name, w) in enumerate(self.columns):
            header.grid_columnconfigure(i, weight=w, minsize=w)
            ctk.CTkLabel(header, text=name, font=("Segoe UI Semibold", 12),
                         text_color=Theme.c("text_muted"), anchor="w").grid(
                row=0, column=i, sticky="w", padx=10, pady=8)

    def set_rows(self, rows: list[list], row_ids: list | None = None,
                 row_colors: list | None = None):
        # clear existing body rows (keep header at index 0)
        for child in self.winfo_children()[1:]:
            child.destroy()
        if not rows:
            empty = ctk.CTkLabel(self, text="No records found.",
                                 text_color=Theme.c("text_muted"),
                                 font=("Segoe UI", 13))
            empty.pack(pady=30)
            return
        for idx, row in enumerate(rows):
            rid = row_ids[idx] if row_ids else None
            rc = row_colors[idx] if row_colors else None
            self._add_row(row, rid, rc)

    def _add_row(self, row, rid, rc):
        rowf = ctk.CTkFrame(self, fg_color=Theme.c("surface"),
                            corner_radius=10, height=42)
        rowf.pack(fill="x", pady=3)
        for i, (_, w) in enumerate(self.columns):
            rowf.grid_columnconfigure(i, weight=w, minsize=w)
            text = str(row[i]) if i < len(row) else ""
            color = rc if (rc and i == len(self.columns) - 1) else Theme.c("text")
            ctk.CTkLabel(rowf, text=text, font=("Segoe UI", 12),
                         text_color=color, anchor="w").grid(
                row=0, column=i, sticky="w", padx=10, pady=9)
        if self.on_row_click and rid is not None:
            for widget in (rowf, *rowf.winfo_children()):
                widget.bind("<Button-1>", lambda e, _id=rid: self.on_row_click(_id))
                widget.configure(cursor="hand2")
