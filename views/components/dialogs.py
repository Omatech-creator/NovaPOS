"""Reusable modal dialogs: a generic form dialog and confirm/prompt helpers."""
from __future__ import annotations

import customtkinter as ctk

from utils.theme import Theme
from views.components.widgets import danger_button, ghost_button, primary_button


class FormDialog(ctk.CTkToplevel):
    """
    Build a modal form from a field spec and return the entered values.

    fields: list of dicts:
        {"key","label","type":"entry|combo|date","values":[...],"value":...}
    on_submit(data_dict) -> (ok: bool, message: str)
    """

    def __init__(self, master, title: str, fields: list[dict], on_submit,
                 width=460):
        super().__init__(master)
        self.title(title)
        self.configure(fg_color=Theme.c("bg"))
        self.on_submit = on_submit
        self.fields = fields
        self.widgets: dict = {}
        self.resizable(False, False)

        self.grab_set()
        self.attributes("-topmost", True)

        wrap = ctk.CTkScrollableFrame(self, fg_color="transparent", width=width,
                                      height=min(560, 90 + len(fields) * 64))
        wrap.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(wrap, text=title, font=("Segoe UI Semibold", 18),
                     text_color=Theme.c("text")).pack(anchor="w", pady=(0, 14))

        for f in fields:
            ctk.CTkLabel(wrap, text=f["label"], font=("Segoe UI", 12),
                         text_color=Theme.c("text_muted")).pack(
                anchor="w", pady=(6, 2))
            ftype = f.get("type", "entry")
            if ftype == "combo":
                var = ctk.StringVar(value=str(f.get("value", "")))
                w = ctk.CTkOptionMenu(wrap, values=[str(v) for v in f["values"]],
                                      variable=var, width=width - 40, height=36,
                                      corner_radius=10,
                                      fg_color=Theme.c("surface_alt"),
                                      button_color=Theme.c("primary"))
                w.pack(fill="x")
                self.widgets[f["key"]] = ("combo", var)
            else:
                w = ctk.CTkEntry(wrap, width=width - 40, height=36,
                                 corner_radius=10,
                                 fg_color=Theme.c("surface"),
                                 placeholder_text=f.get("placeholder", ""))
                if f.get("value") not in (None, ""):
                    w.insert(0, str(f["value"]))
                w.pack(fill="x")
                self.widgets[f["key"]] = ("entry", w)

        self.msg = ctk.CTkLabel(wrap, text="", text_color=Theme.c("danger"),
                                font=("Segoe UI", 11))
        self.msg.pack(anchor="w", pady=(8, 4))

        btns = ctk.CTkFrame(wrap, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        primary_button(btns, "Save", self._submit, width=120).pack(side="right")
        ghost_button(btns, "Cancel", self.destroy, width=110).pack(
            side="right", padx=(0, 10))

    def _collect(self) -> dict:
        data = {}
        for key, (kind, w) in self.widgets.items():
            data[key] = w.get().strip() if kind == "entry" else w.get()
        return data

    def _submit(self):
        ok, message = self.on_submit(self._collect())
        if ok:
            self.destroy()
        else:
            self.msg.configure(text=message)


class ConfirmDialog(ctk.CTkToplevel):
    def __init__(self, master, title: str, message: str, on_yes,
                 danger: bool = True):
        super().__init__(master)
        self.title(title)
        self.configure(fg_color=Theme.c("bg"))
        self.resizable(False, False)
        self.grab_set()
        self.attributes("-topmost", True)

        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(padx=26, pady=24)
        ctk.CTkLabel(frame, text=title, font=("Segoe UI Semibold", 16),
                     text_color=Theme.c("text")).pack(anchor="w")
        ctk.CTkLabel(frame, text=message, font=("Segoe UI", 12),
                     text_color=Theme.c("text_muted"), wraplength=320,
                     justify="left").pack(anchor="w", pady=(8, 18))
        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(fill="x")

        def _yes():
            on_yes()
            self.destroy()

        (danger_button if danger else primary_button)(
            btns, "Confirm", _yes, width=120).pack(side="right")
        ghost_button(btns, "Cancel", self.destroy, width=110).pack(
            side="right", padx=(0, 10))


class DisplayDialog(ctk.CTkToplevel):
    """Adjustable UI: interface zoom, text size, and panel visibility toggles."""

    def __init__(self, master, cart_view=None):
        super().__init__(master)
        from utils import ui_prefs
        self.ui_prefs = ui_prefs
        self.cart_view = cart_view
        self.title("Display & Layout")
        self.geometry("420x520")
        self.configure(fg_color=Theme.c("bg"))
        self.resizable(False, False)
        self.grab_set()
        self.attributes("-topmost", True)

        wrap = ctk.CTkFrame(self, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=22, pady=22)
        ctk.CTkLabel(wrap, text="Display & Layout",
                     font=("Segoe UI Semibold", 20),
                     text_color=Theme.c("text")).pack(anchor="w", pady=(0, 14))

        # --- interface zoom ---
        self.ui_lbl = self._stepper(
            wrap, "Interface size", "Scales the whole interface",
            int(ui_prefs.get_ui_scale() * 100), self._ui_minus, self._ui_plus)
        # --- text size ---
        self.font_lbl = self._stepper(
            wrap, "Text size", "Adjusts text only",
            int(ui_prefs.get_font_scale() * 100), self._font_minus,
            self._font_plus)

        ctk.CTkLabel(wrap, text="Panels", font=("Segoe UI Semibold", 14),
                     text_color=Theme.c("text")).pack(anchor="w", pady=(18, 6))
        self._toggle(wrap, "Show action panel", "show_right_panel")
        self._toggle(wrap, "Show status bar", "show_status")
        self._toggle(wrap, "Show recent searches", "show_recent")

        ghost_button(wrap, "Done", self.destroy, width=120).pack(
            anchor="e", pady=(24, 0))

    # ----- stepper rows --------------------------------------------------- #
    def _stepper(self, parent, title, sub, value, on_minus, on_plus):
        card = ctk.CTkFrame(parent, fg_color=Theme.c("surface_alt"),
                            corner_radius=14)
        card.pack(fill="x", pady=6)
        txt = ctk.CTkFrame(card, fg_color="transparent")
        txt.pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(txt, text=title, font=("Segoe UI Semibold", 14),
                     text_color=Theme.c("text"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(txt, text=sub, font=("Segoe UI", 11),
                     text_color=Theme.c("text_muted"), anchor="w").pack(anchor="w")
        ctrl = ctk.CTkFrame(card, fg_color="transparent")
        ctrl.pack(side="right", padx=14)
        ctk.CTkButton(ctrl, text="−", width=38, height=38, corner_radius=10,
                      fg_color=Theme.c("surface"), hover_color=Theme.c("hover"),
                      text_color=Theme.c("text"), font=("Segoe UI Semibold", 18),
                      command=on_minus).pack(side="left")
        lbl = ctk.CTkLabel(ctrl, text=f"{value}%", width=58,
                           font=("Segoe UI Semibold", 15),
                           text_color=Theme.c("text"))
        lbl.pack(side="left")
        ctk.CTkButton(ctrl, text="+", width=38, height=38, corner_radius=10,
                      fg_color=Theme.c("primary"),
                      hover_color=Theme.c("primary_hover"),
                      font=("Segoe UI Semibold", 18),
                      command=on_plus).pack(side="left")
        return lbl

    def _ui_minus(self):
        v = self.ui_prefs.set_ui_scale(self.ui_prefs.get_ui_scale() - 0.1)
        self.ui_lbl.configure(text=f"{int(v * 100)}%")

    def _ui_plus(self):
        v = self.ui_prefs.set_ui_scale(self.ui_prefs.get_ui_scale() + 0.1)
        self.ui_lbl.configure(text=f"{int(v * 100)}%")

    def _font_minus(self):
        v = self.ui_prefs.set_font_scale(self.ui_prefs.get_font_scale() - 0.1)
        self.font_lbl.configure(text=f"{int(v * 100)}%")

    def _font_plus(self):
        v = self.ui_prefs.set_font_scale(self.ui_prefs.get_font_scale() + 0.1)
        self.font_lbl.configure(text=f"{int(v * 100)}%")

    # ----- toggles -------------------------------------------------------- #
    def _toggle(self, parent, label, key):
        var = ctk.BooleanVar(value=self.ui_prefs.get_bool(key, True))

        def changed():
            self.ui_prefs.set_bool(key, var.get())
            if self.cart_view and hasattr(self.cart_view, "apply_layout"):
                self.cart_view.apply_layout()

        ctk.CTkSwitch(parent, text=label, variable=var, command=changed,
                      font=("Segoe UI", 13), progress_color=Theme.c("primary"),
                      text_color=Theme.c("text")).pack(anchor="w", pady=6)
