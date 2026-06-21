"""
Scalable font registry.

Every font created through ``F()`` is tracked, so a single ``set_scale()`` call
live-resizes all text in the app — powering the adjustable "Text size" control
independently of the overall interface zoom.
"""
from __future__ import annotations

import customtkinter as ctk

_scale: float = 1.0
_registry: list = []          # list of [CTkFont, base_size, bold]


def set_scale(scale: float) -> None:
    global _scale
    _scale = max(0.6, min(1.8, scale))
    for item in _registry:
        font, base, _bold = item
        try:
            font.configure(size=max(7, int(round(base * _scale))))
        except Exception:
            pass


def get_scale() -> float:
    return _scale


def F(size: int, bold: bool = False, family: str = "Segoe UI") -> ctk.CTkFont:
    """Return a tracked, scalable CTkFont."""
    font = ctk.CTkFont(family=family,
                       size=max(7, int(round(size * _scale))),
                       weight="bold" if bold else "normal")
    _registry.append([font, size, bold])
    return font
