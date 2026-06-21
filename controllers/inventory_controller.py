"""Inventory: stock adjustments, movement history, alerts."""
from __future__ import annotations

from datetime import date, timedelta

from controllers.auth_controller import AuthController
from database.db import session_scope
from models import Product, StockMovement
from utils.helpers import safe_int


class InventoryController:
    @staticmethod
    def adjust_stock(product_id: int, change: int, reason: str,
                     note: str = "") -> tuple[bool, str]:
        change = safe_int(change)
        if change == 0:
            return False, "Quantity change cannot be zero."
        with session_scope() as s:
            p = s.get(Product, product_id)
            if not p:
                return False, "Product not found."
            if p.stock_quantity + change < 0:
                return False, "Adjustment would make stock negative."
            p.stock_quantity += change
            s.add(StockMovement(product_id=product_id, change=change,
                                reason=reason, note=note))
        AuthController.log("stock_adjust", f"{product_id} {change} ({reason})")
        return True, "Stock updated."

    @staticmethod
    def movements(limit: int = 200) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(StockMovement)
                    .order_by(StockMovement.created_at.desc()).limit(limit).all())
            out = []
            for m in rows:
                p = s.get(Product, m.product_id)
                out.append({"time": m.created_at.strftime("%Y-%m-%d %H:%M"),
                            "product": p.name if p else f"#{m.product_id}",
                            "change": m.change, "reason": m.reason,
                            "note": m.note or ""})
            return out

    @staticmethod
    def low_stock() -> list[dict]:
        with session_scope() as s:
            rows = (s.query(Product)
                    .filter(Product.active.is_(True),
                            Product.stock_quantity <= Product.min_stock)
                    .order_by(Product.stock_quantity).all())
            return [{"id": p.id, "name": p.name, "stock": p.stock_quantity,
                     "min": p.min_stock} for p in rows]

    @staticmethod
    def out_of_stock() -> list[dict]:
        with session_scope() as s:
            rows = (s.query(Product)
                    .filter(Product.active.is_(True), Product.stock_quantity <= 0)
                    .all())
            return [{"id": p.id, "name": p.name} for p in rows]

    @staticmethod
    def expiring(days: int = 30) -> list[dict]:
        cutoff = date.today() + timedelta(days=days)
        with session_scope() as s:
            rows = (s.query(Product)
                    .filter(Product.active.is_(True),
                            Product.expiry_date.isnot(None),
                            Product.expiry_date <= cutoff)
                    .order_by(Product.expiry_date).all())
            return [{"id": p.id, "name": p.name,
                     "expiry": p.expiry_date.isoformat()} for p in rows]
