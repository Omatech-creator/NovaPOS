"""Small reusable helpers shared across controllers and views."""
from __future__ import annotations

import random
from datetime import datetime

from database.db import session_scope
from models import Setting


def money(value: float | int | None, symbol: str | None = None) -> str:
    """Format a number as currency using the configured symbol."""
    symbol = symbol if symbol is not None else get_setting("currency", "$")
    return f"{symbol}{(value or 0):,.2f}"


def get_setting(key: str, default: str = "") -> str:
    with session_scope() as s:
        row = s.get(Setting, key)
        return row.value if row and row.value is not None else default


def set_setting(key: str, value: str) -> None:
    with session_scope() as s:
        row = s.get(Setting, key)
        if row:
            row.value = value
        else:
            s.add(Setting(key=key, value=value))


def all_settings() -> dict[str, str]:
    with session_scope() as s:
        return {r.key: r.value for r in s.query(Setting).all()}


def new_invoice_no() -> str:
    """Time-based unique invoice number."""
    return "INV" + datetime.now().strftime("%y%m%d%H%M%S") + str(random.randint(10, 99))


def new_po_number() -> str:
    return "PO" + datetime.now().strftime("%y%m%d%H%M%S")


def safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def open_file(path) -> bool:
    """Open a file with the OS default application. Returns success flag."""
    import os
    import subprocess
    import sys
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))            # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception:
        return False
