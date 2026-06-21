"""
Barcode & QR-code generation utilities.

USB barcode scanners behave like keyboards (they "type" the code then press
Enter), so scanning needs no library — the Sales screen just listens for input.
This module handles *generating* barcode label images and QR codes, with
graceful fallbacks if the optional libraries are missing.
"""
from __future__ import annotations

from pathlib import Path

from config.settings import EXPORTS_DIR


def generate_barcode(code: str, out_dir: Path | None = None) -> Path | None:
    """Render *code* as a Code128 PNG. Returns the file path or None."""
    try:
        import barcode
        from barcode.writer import ImageWriter
    except Exception:
        return None

    out_dir = out_dir or EXPORTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"barcode_{code}"
    try:
        ean = barcode.get("code128", str(code), writer=ImageWriter())
        saved = ean.save(str(path))   # appends .png
        return Path(saved)
    except Exception:
        return None


def generate_qr(data: str, out_dir: Path | None = None) -> Path | None:
    """Render *data* as a QR code PNG. Returns the file path or None."""
    try:
        import qrcode
    except Exception:
        return None

    out_dir = out_dir or EXPORTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "qr_code.png"
    try:
        img = qrcode.make(data)
        img.save(path)
        return path
    except Exception:
        return None
