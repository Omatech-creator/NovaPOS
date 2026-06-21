"""
Generic exporters for reports & tables: CSV, Excel (openpyxl) and PDF (ReportLab).

Each function accepts a list of column headers and a list of row tuples/lists,
keeping them reusable across every report in the app.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from config.settings import EXPORTS_DIR


def _stamp(name: str, ext: str) -> Path:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return EXPORTS_DIR / f"{name}_{ts}.{ext}"


def export_csv(name: str, headers: list[str], rows: list[list]) -> Path:
    path = _stamp(name, "csv")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)
    return path


def export_excel(name: str, headers: list[str], rows: list[list],
                 title: str | None = None) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = (name[:28] or "Report")

    header_fill = PatternFill("solid", fgColor="4F7CFF")
    header_font = Font(bold=True, color="FFFFFF")

    start = 1
    if title:
        ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=14)
        start = 3

    for col, head in enumerate(headers, start=1):
        cell = ws.cell(row=start, column=col, value=head)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r, row in enumerate(rows, start=start + 1):
        for c, val in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=val)

    # Auto width
    for col in range(1, len(headers) + 1):
        letter = ws.cell(row=start, column=col).column_letter
        longest = max([len(str(headers[col - 1]))] +
                      [len(str(row[col - 1])) for row in rows] or [0]) + 2
        ws.column_dimensions[letter].width = min(longest, 45)

    path = _stamp(name, "xlsx")
    wb.save(path)
    return path


def export_pdf(name: str, headers: list[str], rows: list[list],
               title: str | None = None) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    )

    path = _stamp(name, "pdf")
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4),
                            title=title or name)
    styles = getSampleStyleSheet()
    story = []
    if title:
        story.append(Paragraph(title, styles["Title"]))
        story.append(Spacer(1, 12))

    data = [headers] + [[str(c) for c in row] for row in rows]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F7CFF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f3f5fb")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    doc.build(story)
    return path
