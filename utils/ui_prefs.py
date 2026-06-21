"""
User-adjustable display preferences (persisted in the settings table):

  * ui_scale        — overall interface zoom (CustomTkinter widget scaling)
  * font_scale      — text size multiplier (utils.fonts registry)
  * show_right_panel / show_status / show_recent — panel visibility toggles
  * cart_split      — draggable divider ratio on the register screen
"""
from __future__ import annotations

import customtkinter as ctk

from utils import fonts
from utils.helpers import get_setting, set_setting

UI_MIN, UI_MAX = 0.8, 1.5
FONT_MIN, FONT_MAX = 0.8, 1.6


def get_float(key: str, default: float) -> float:
    try:
        return float(get_setting(key, str(default)))
    except (TypeError, ValueError):
        return default


def get_bool(key: str, default: bool = True) -> bool:
    return get_setting(key, "1" if default else "0") in ("1", "true", "True")


def set_bool(key: str, value: bool) -> None:
    set_setting(key, "1" if value else "0")


def apply_startup() -> None:
    """Apply saved zoom + font scale at launch."""
    ctk.set_widget_scaling(get_float("ui_scale", 1.0))
    fonts.set_scale(get_float("font_scale", 1.0))


def set_ui_scale(value: float) -> float:
    value = round(max(UI_MIN, min(UI_MAX, value)), 2)
    ctk.set_widget_scaling(value)
    set_setting("ui_scale", f"{value:.2f}")
    return value


def get_ui_scale() -> float:
    return get_float("ui_scale", 1.0)


def set_font_scale(value: float) -> float:
    value = round(max(FONT_MIN, min(FONT_MAX, value)), 2)
    fonts.set_scale(value)
    set_setting("font_scale", f"{value:.2f}")
    return value


def get_font_scale() -> float:
    return get_float("font_scale", 1.0)
