"""
Report builders. Each returns (headers, rows) so the same data can flow into the
on-screen table or into utils.exporter for PDF/Excel/CSV.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func

from database.db import session_scope
from models import (
    Customer, Expense, Product, Sale, SaleItem, Supplier,
)


def _range(period: str) -> tuple[datetime, datetime]:
    now = datetime.now()
    end = now + timedelta(days=1)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "daily":
        return today, end
    if period == "weekly":
        return today - timedelta(days=today.weekday()), end
    if period == "monthly":
        return today.replace(day=1), end
    if period == "yearly":
        return today.replace(month=1, day=1), end
    return datetime(2000, 1, 1), end   # all-time


class ReportController:
    @staticmethod
    def sales_report(period: str = "monthly"):
        start, end = _range(period)
        headers = ["Invoice", "Date", "Customer", "Subtotal", "Tax",
                   "Discount", "Total", "Profit", "Payment"]
        with session_scope() as s:
            rows = (s.query(Sale).filter(Sale.status == "completed",
                                         Sale.created_at >= start,
                                         Sale.created_at < end)
                    .order_by(Sale.created_at.desc()).all())
            data = []
            for r in rows:
                cust = s.get(Customer, r.customer_id) if r.customer_id else None
                data.append([r.invoice_no,
                             r.created_at.strftime("%Y-%m-%d %H:%M"),
                             cust.name if cust else "Walk-in",
                             round(r.subtotal, 2), round(r.tax_total, 2),
                             round(r.discount_total, 2), round(r.grand_total, 2),
                             round(r.profit, 2), r.payment_method])
            return headers, data

    @staticmethod
    def profit_report(period: str = "monthly"):
        start, end = _range(period)
        headers = ["Product", "Qty Sold", "Revenue", "Cost", "Profit"]
        with session_scope() as s:
            rows = (s.query(
                        SaleItem.product_name,
                        func.sum(SaleItem.quantity),
                        func.sum(SaleItem.line_total),
                        func.sum(SaleItem.unit_cost * SaleItem.quantity))
                    .join(Sale, Sale.id == SaleItem.sale_id)
                    .filter(Sale.status == "completed",
                            Sale.created_at >= start, Sale.created_at < end)
                    .group_by(SaleItem.product_name)
                    .order_by(func.sum(SaleItem.line_total).desc()).all())
            data = []
            for name, qty, rev, cost in rows:
                rev = float(rev or 0); cost = float(cost or 0)
                data.append([name, int(qty or 0), round(rev, 2),
                             round(cost, 2), round(rev - cost, 2)])
            return headers, data

    @staticmethod
    def inventory_report():
        headers = ["Name", "SKU", "Category", "Stock", "Min", "Cost",
                   "Price", "Stock Value"]
        with session_scope() as s:
            rows = (s.query(Product).filter(Product.active.is_(True))
                    .order_by(Product.name).all())
            return headers, [
                [p.name, p.sku or "", p.category.name if p.category else "",
                 p.stock_quantity, p.min_stock, round(p.purchase_price, 2),
                 round(p.selling_price, 2),
                 round(p.stock_quantity * p.purchase_price, 2)]
                for p in rows]

    @staticmethod
    def customer_report():
        headers = ["Name", "Phone", "Membership", "Points", "Orders", "Spent"]
        with session_scope() as s:
            data = []
            for c in s.query(Customer).order_by(Customer.name).all():
                agg = (s.query(func.count(Sale.id),
                               func.coalesce(func.sum(Sale.grand_total), 0))
                       .filter(Sale.customer_id == c.id,
                               Sale.status == "completed").first())
                data.append([c.name, c.phone or "", c.membership,
                             c.reward_points, int(agg[0]), round(float(agg[1]), 2)])
            return headers, data

    @staticmethod
    def supplier_report():
        headers = ["Name", "Contact", "Phone", "Outstanding"]
        with session_scope() as s:
            return headers, [
                [x.name, x.contact_person or "", x.phone or "",
                 round(x.outstanding_balance, 2)]
                for x in s.query(Supplier).order_by(Supplier.name).all()]

    @staticmethod
    def tax_report(period: str = "monthly"):
        start, end = _range(period)
        headers = ["Invoice", "Date", "Taxable", "Tax", "Total"]
        with session_scope() as s:
            rows = (s.query(Sale).filter(Sale.status == "completed",
                                         Sale.created_at >= start,
                                         Sale.created_at < end).all())
            data = [[r.invoice_no, r.created_at.strftime("%Y-%m-%d"),
                     round(r.subtotal - r.discount_total, 2),
                     round(r.tax_total, 2), round(r.grand_total, 2)] for r in rows]
            return headers, data

    @staticmethod
    def expense_report(period: str = "monthly"):
        start, end = _range(period)
        headers = ["Title", "Category", "Amount", "Date", "Note"]
        with session_scope() as s:
            rows = (s.query(Expense).filter(Expense.created_at >= start,
                                            Expense.created_at < end)
                    .order_by(Expense.created_at.desc()).all())
            return headers, [[e.title, e.category or "", round(e.amount, 2),
                              e.created_at.strftime("%Y-%m-%d"), e.note or ""]
                             for e in rows]


class ExpenseController:
    @staticmethod
    def add(title: str, category: str, amount: float, note: str = "") -> tuple[bool, str]:
        from utils.helpers import safe_float
        if not title.strip():
            return False, "Title required."
        with session_scope() as s:
            s.add(Expense(title=title.strip(), category=category,
                          amount=safe_float(amount), note=note))
        return True, "Expense added."

    @staticmethod
    def list_expenses(limit: int = 200) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(Expense).order_by(Expense.created_at.desc())
                    .limit(limit).all())
            return [{"id": e.id, "title": e.title, "category": e.category or "",
                     "amount": e.amount,
                     "date": e.created_at.strftime("%Y-%m-%d"),
                     "note": e.note or ""} for e in rows]
