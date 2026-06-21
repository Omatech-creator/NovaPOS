"""
Receipt generation.

Two outputs:
  * build_receipt_pdf() — a narrow thermal-style PDF (80mm) with logo area,
    QR code, tax summary and footer, suitable for preview & printing.
  * build_receipt_text() — a plain-text ESC/POS-friendly receipt that can be
    streamed straight to a Windows thermal printer.

print_pdf_windows() sends a file to the default printer via the OS.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from config.settings import RECEIPTS_DIR
from utils.barcode_util import generate_qr
from utils.helpers import get_setting, money


# --------------------------------------------------------------------------- #
# PDF receipt
# --------------------------------------------------------------------------- #
def build_receipt_pdf(sale: dict, items: list[dict]) -> Path | None:
    """
    *sale* keys: invoice_no, date, cashier, customer, subtotal, discount_total,
                 tax_total, grand_total, paid_amount, change_amount, payment_method
    *items*: list of {name, qty, unit_price, line_total}
    """
    try:
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas
    except Exception:
        return build_receipt_text(sale, items)  # fall back to text

    width = 80 * mm
    line_h = 4.6 * mm
    n_lines = len(items) + 22
    height = max(150 * mm, n_lines * line_h)

    path = RECEIPTS_DIR / f"receipt_{sale['invoice_no']}.pdf"
    c = canvas.Canvas(str(path), pagesize=(width, height))
    y = height - 8 * mm
    cur = get_setting("currency", "$")

    def center(text, size=8, bold=False, dy=line_h):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawCentredString(width / 2, y, text)
        y -= dy

    def row(left, right, size=7.5):
        nonlocal y
        c.setFont("Helvetica", size)
        c.drawString(4 * mm, y, str(left)[:30])
        c.drawRightString(width - 4 * mm, y, str(right))
        y -= line_h

    def rule():
        nonlocal y
        c.setDash(1, 2)
        c.line(4 * mm, y, width - 4 * mm, y)
        c.setDash()
        y -= line_h * 0.7

    center(get_setting("business_name", "Nova Retail"), 11, True)
    center(get_setting("address", ""), 6.5)
    center(f"Tel: {get_setting('phone', '')}", 6.5)
    center(f"GST: {get_setting('gst_number', '')}", 6.5)
    rule()
    row("Invoice:", sale["invoice_no"])
    row("Date:", sale.get("date", datetime.now().strftime("%Y-%m-%d %H:%M")))
    row("Cashier:", sale.get("cashier", "-"))
    row("Customer:", sale.get("customer", "Walk-in"))
    rule()
    row("Item  (Qty x Price)", "Total", 7.5)
    rule()
    for it in items:
        c.setFont("Helvetica", 7.5)
        c.drawString(4 * mm, y, str(it["name"])[:34])
        y -= line_h
        row(f"   {it['qty']} x {money(it['unit_price'], cur)}",
            money(it["line_total"], cur))
    rule()
    row("Subtotal", money(sale["subtotal"], cur))
    row("Discount", "-" + money(sale.get("discount_total", 0), cur))
    row("Tax", money(sale.get("tax_total", 0), cur))
    c.setFont("Helvetica-Bold", 9)
    row("GRAND TOTAL", money(sale["grand_total"], cur))
    rule()
    row("Payment", sale.get("payment_method", "Cash"))
    row("Paid", money(sale.get("paid_amount", 0), cur))
    row("Change", money(sale.get("change_amount", 0), cur))
    rule()

    # QR code with invoice + total for verification
    qr = generate_qr(f"{sale['invoice_no']}|{sale['grand_total']}")
    if qr and qr.exists():
        try:
            size = 26 * mm
            c.drawImage(str(qr), (width - size) / 2, y - size, size, size)
            y -= size + line_h
        except Exception:
            pass

    center(get_setting("invoice_footer", "Thank you!"), 7.5, True)
    center("Powered by NovaPOS", 6)
    c.showPage()
    c.save()
    return path


# --------------------------------------------------------------------------- #
# Plain-text / ESC-POS receipt
# --------------------------------------------------------------------------- #
def build_receipt_text(sale: dict, items: list[dict], width: int = 42) -> Path:
    cur = get_setting("currency", "$")

    def line(ch="-"):
        return ch * width

    def lr(left, right):
        right = str(right)
        return f"{left[:width-len(right)-1]:<{width-len(right)}}{right}"

    out = [
        get_setting("business_name", "Nova Retail").center(width),
        get_setting("address", "").center(width),
        f"Tel: {get_setting('phone','')}".center(width),
        line("="),
        lr("Invoice:", sale["invoice_no"]),
        lr("Date:", sale.get("date", datetime.now().strftime("%Y-%m-%d %H:%M"))),
        lr("Cashier:", sale.get("cashier", "-")),
        lr("Customer:", sale.get("customer", "Walk-in")),
        line(),
    ]
    for it in items:
        out.append(str(it["name"])[:width])
        out.append(lr(f"  {it['qty']} x {money(it['unit_price'], cur)}",
                      money(it["line_total"], cur)))
    out += [
        line(),
        lr("Subtotal", money(sale["subtotal"], cur)),
        lr("Discount", "-" + money(sale.get("discount_total", 0), cur)),
        lr("Tax", money(sale.get("tax_total", 0), cur)),
        lr("TOTAL", money(sale["grand_total"], cur)),
        line("="),
        lr("Payment", sale.get("payment_method", "Cash")),
        lr("Paid", money(sale.get("paid_amount", 0), cur)),
        lr("Change", money(sale.get("change_amount", 0), cur)),
        line(),
        get_setting("invoice_footer", "Thank you!").center(width),
        "Powered by NovaPOS".center(width),
        "\n\n\n",
    ]
    text = "\n".join(out)
    path = RECEIPTS_DIR / f"receipt_{sale['invoice_no']}.txt"
    path.write_text(text, encoding="utf-8")
    return path


# --------------------------------------------------------------------------- #
# Printing
# --------------------------------------------------------------------------- #
def print_file_windows(path: Path) -> bool:
    """Send a file to the default Windows printer. Returns success flag."""
    try:
        os.startfile(str(path), "print")   # type: ignore[attr-defined]
        return True
    except Exception:
        try:
            os.startfile(str(path))        # at least open it
            return True
        except Exception:
            return False
