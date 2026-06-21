"""
Build a single portable NovaPOS.exe (no Python install needed on the target PC).

Usage:
    python build_portable.py

Output: dist/NovaPOS.exe  — copy it anywhere; it creates its database and data
folders next to itself on first run. Heavy/unused libraries are excluded to keep
the file small.
"""
from __future__ import annotations

import PyInstaller.__main__

ARGS = [
    "main.py",
    "--name", "NovaPOS",
    "--onefile",
    "--windowed",
    "--noconfirm",
    "--clean",
    "--icon", "assets/icons/app.ico",
    "--collect-all", "customtkinter",
    # trim size: exclude libraries we don't ship
    "--exclude-module", "matplotlib",
    "--exclude-module", "numpy",
    "--exclude-module", "scipy",
    "--exclude-module", "pandas",
    "--exclude-module", "PyQt5",
    "--exclude-module", "PyQt6",
    "--exclude-module", "PySide2",
    "--exclude-module", "PySide6",
    "--exclude-module", "IPython",
    "--exclude-module", "pytest",
    "--exclude-module", "tkinter.test",
    "--exclude-module", "test",
]

if __name__ == "__main__":
    PyInstaller.__main__.run(ARGS)
