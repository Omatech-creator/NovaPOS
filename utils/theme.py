"""
Theme helper — central place to switch between dark/light palettes and feed
CustomTkinter. Views ask the theme for color tokens instead of hard-coding hex.
"""
from __future__ import annotations

import customtkinter as ctk

from config.settings import COLORS


class Theme:
    """Singleton-ish holder for the active palette."""

    mode = "dark"

    @classmethod
    def apply(cls, mode: str = "dark") -> None:
        cls.mode = mode if mode in COLORS else "dark"
        ctk.set_appearance_mode("dark" if cls.mode == "dark" else "light")
        ctk.set_default_color_theme("blue")

    @classmethod
    def c(cls, token: str) -> str:
        """Return a color value for *token* in the active palette."""
        return COLORS[cls.mode].get(token, "#888888")

    @classmethod
    def toggle(cls) -> str:
        cls.apply("light" if cls.mode == "dark" else "dark")
        return cls.mode
