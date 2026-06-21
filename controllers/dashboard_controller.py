"""Aggregations powering the dashboard widgets & charts."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func

from database.db import session_scope
from models import Customer, Product, PurchaseOrder, Sale, SaleItem, Supplier


def _between(s, start, end):
    return s.query(Sale).filter(Sale.status == "completed",
                                Sale.created_at >= start, Sale.created_at < end)


class DashboardController:
    @staticmethod
    def summary() -> dict:
        now = datetime.now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow = today + timedelta(days=1)
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)

        with session_scope() as s:
            def agg(start, end):
                q = _between(s, start, end)
                total = q.with_entities(func.coalesce(func.sum(Sale.grand_total), 0)).scalar()
                profit = q.with_entities(func.coalesce(func.sum(Sale.profit), 0)).scalar()
                return float(total or 0), float(profit or 0)

            today_sales, today_profit = agg(today, tomorrow)
            week_sales, _ = agg(week_start, tomorrow)
            month_sales, month_profit = agg(month_start, tomorrow)

            total_products = s.query(Product).filter(Product.active.is_(True)).count()
            low_stock = (s.query(Product)
                         .filter(Product.active.is_(True),
                                 Product.stock_quantity <= Product.min_stock).count())
            customers = s.query(Customer).count()
            suppliers = s.query(Supplier).count()
            pending_po = (s.query(PurchaseOrder)
                          .filter(PurchaseOrder.status == "pending").count())

            return {
                "today_sales": today_sales, "today_profit": today_profit,
                "week_sales": week_sales, "month_sales": month_sales,
                "month_profit": month_profit, "total_products": total_products,
                "low_stock": low_stock, "customers": customers,
                "suppliers": suppliers, "pending_po": pending_po,
            }

    @staticmethod
    def sales_trend(days: int = 14) -> tuple[list[str], list[float], list[float]]:
        """Return (labels, sales, profit) for the last *days* days."""
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        labels, sales, profit = [], [], []
        with session_scope() as s:
            for i in range(days - 1, -1, -1):
                d0 = today - timedelta(days=i)
                d1 = d0 + timedelta(days=1)
                q = _between(s, d0, d1)
                total = q.with_entities(func.coalesce(func.sum(Sale.grand_total), 0)).scalar()
                pr = q.with_entities(func.coalesce(func.sum(Sale.profit), 0)).scalar()
                labels.append(d0.strftime("%m/%d"))
                sales.append(round(float(total or 0), 2))
                profit.append(round(float(pr or 0), 2))
        return labels, sales, profit

    @staticmethod
    def top_products(limit: int = 5) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(SaleItem.product_name,
                            func.sum(SaleItem.quantity).label("qty"),
                            func.sum(SaleItem.line_total).label("revenue"))
                    .join(Sale, Sale.id == SaleItem.sale_id)
                    .filter(Sale.status == "completed")
                    .group_by(SaleItem.product_name)
                    .order_by(func.sum(SaleItem.quantity).desc())
                    .limit(limit).all())
            return [{"name": r[0], "qty": int(r[1]), "revenue": float(r[2])}
                    for r in rows]

    @staticmethod
    def recent_sales(limit: int = 8) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(Sale).filter(Sale.status == "completed")
                    .order_by(Sale.created_at.desc()).limit(limit).all())
            return [{"invoice_no": r.invoice_no,
                     "date": r.created_at.strftime("%m-%d %H:%M"),
                     "total": r.grand_total, "method": r.payment_method}
                    for r in rows]
