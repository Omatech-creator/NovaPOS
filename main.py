"""
NovaPOS — application entry point.

Boots the database, applies the saved theme, then shows the login screen and
swaps to the main window on a successful sign-in. Keeps a single CTk root and
swaps top-level frames so the window never flickers between screens.
"""
from __future__ import annotations

import sys
import traceback

import customtkinter as ctk

from config.settings import APP_MIN_SIZE, APP_NAME, APP_WINDOW_SIZE
from database.seed import run as seed_database
from utils.helpers import get_setting
from utils.theme import Theme


class POSApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry(APP_WINDOW_SIZE)
        self.minsize(*APP_MIN_SIZE)

        # Apply persisted theme + UI scale/font preferences before building UI.
        Theme.apply(get_setting("theme", "dark"))
        from utils import ui_prefs
        ui_prefs.apply_startup()
        self.configure(fg_color=Theme.c("bg"))
        self._set_app_icon()

        self.current_frame = None
        self.show_login()

    def _set_app_icon(self):
        """Set the window / taskbar icon (generates it on first run)."""
        import tkinter as tk

        from config.settings import ICONS_DIR
        from utils import make_icon
        make_icon.ensure()
        # Make Windows show our icon (not python.exe) in the taskbar.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "NovaPOS.Retail.POS.1")
        except Exception:
            pass
        ico = ICONS_DIR / "app.ico"
        png = ICONS_DIR / "app.png"
        try:
            if ico.exists():
                self.iconbitmap(default=str(ico))
        except Exception:
            pass
        try:
            if png.exists():
                self._icon_img = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._icon_img)
        except Exception:
            pass

    # ----- screen switching ---------------------------------------------- #
    def _swap(self, frame):
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = frame
        frame.pack(fill="both", expand=True)

    def show_login(self):
        from views.login_view import LoginView
        self._swap(LoginView(self, on_success=self.show_main))

    def show_main(self):
        from views.main_window import MainWindow
        self._swap(MainWindow(self, on_logout=self.show_login))


def _excepthook(exc_type, exc, tb):
    """Last-resort handler so an unexpected error never silently kills the app."""
    traceback.print_exception(exc_type, exc, tb)


def main():
    sys.excepthook = _excepthook
    try:
        seed_database()   # create + seed DB if needed (idempotent)
    except Exception as exc:
        print(f"Database initialization failed: {exc}")
        raise
    app = POSApp()
    app.mainloop()


if __name__ == "__main__":
    main()
