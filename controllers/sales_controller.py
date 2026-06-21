"""
Sales / checkout logic.

The Sales view keeps a cart of line dicts in memory; this controller turns a
cart into a persisted Sale (decrementing stock, recording movements, updating
loyalty points) and exposes sale history, holds, returns.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from controllers.auth_controller import AuthController, Session
from database.db import session_scope
from models import Customer, Product, Sale, SaleItem, StockMovement
from utils.helpers import new_invoice_no, safe_float, safe_int


class CartLine:
    """A single editable cart line (lives only in the view)."""

    def __init__(self, product: dict, qty: int = 1):
        self.product_id = product["id"]
        self.name = product["name"]
        self.sku = product.get("sku") or ""
        self.image_path = product.get("image_path") or ""
        self.unit_price = product["selling_price"]
        self.unit_cost = product["purchase_price"]
        self.tax = product["tax"]
        self.discount = product["discount"]
        self.qty = qty
        self.max_stock = product["stock_quantity"]

    @property
    def base(self) -> float:
        return self.unit_price * self.qty

    @property
    def discount_amt(self) -> float:
        return self.base * (self.discount / 100.0)

    @property
    def taxable(self) -> float:
        return self.base - self.discount_amt

    @property
    def tax_amt(self) -> float:
        return self.taxable * (self.tax / 100.0)

    @property
    def total(self) -> float:
        return self.taxable + self.tax_amt


class SalesController:
    @staticmethod
    def checkout(lines: list[CartLine], customer_id: int | None,
                 payment_method: str, paid_amount: float,
                 extra_discount: float = 0.0, status: str = "completed",
                 note: str = "") -> tuple[bool, str, dict | None]:
        if not lines:
            return False, "Cart is empty.", None

        with session_scope() as s:
            # Validate stock (only for completed sales).
            if status == "completed":
                for ln in lines:
                    p = s.get(Product, ln.product_id)
                    if not p or p.stock_quantity < ln.qty:
                        avail = p.stock_quantity if p else 0
                        return False, f"Insufficient stock for {ln.name} (have {avail}).", None

            subtotal = sum(ln.base for ln in lines)
            disc_total = sum(ln.discount_amt for ln in lines) + extra_discount
            tax_total = sum(ln.tax_amt for ln in lines)
            grand = subtotal - sum(ln.discount_amt for ln in lines) + tax_total - extra_discount
            grand = round(max(grand, 0), 2)
            profit = sum((ln.unit_price - ln.unit_cost) * ln.qty for ln in lines)

            sale = Sale(
                invoice_no=new_invoice_no(),
                customer_id=customer_id or None,
                cashier_id=Session.user_id,
                subtotal=round(subtotal, 2),
                discount_total=round(disc_total, 2),
                tax_total=round(tax_total, 2),
                grand_total=grand,
                paid_amount=round(paid_amount, 2),
                change_amount=round(max(paid_amount - grand, 0), 2),
                profit=round(profit, 2),
                payment_method=payment_method,
                status=status,
                note=note,
            )
            for ln in lines:
                sale.items.append(SaleItem(
                    product_id=ln.product_id, product_name=ln.name, quantity=ln.qty,
                    unit_price=ln.unit_price, unit_cost=ln.unit_cost,
                    discount=ln.discount, tax=ln.tax, line_total=round(ln.total, 2),
                ))
                if status == "completed":
                    p = s.get(Product, ln.product_id)
                    p.stock_quantity -= ln.qty
                    s.add(StockMovement(product_id=p.id, change=-ln.qty,
                                        reason="sale", note=sale.invoice_no))
            s.add(sale)

            # Loyalty: 1 point per unit of currency spent (completed only).
            if status == "completed" and customer_id:
                cust = s.get(Customer, customer_id)
                if cust:
                    cust.reward_points += int(grand)
            s.flush()

            result = SalesController._sale_dict(s, sale)

        AuthController.log("checkout" if status == "completed" else "hold_bill",
                           f"{result['invoice_no']} total={grand}")
        return True, "Sale completed." if status == "completed" else "Bill held.", result

    @staticmethod
    def _sale_dict(s, sale: Sale) -> dict:
        cust = s.get(Customer, sale.customer_id) if sale.customer_id else None
        cashier_name = sale.cashier.full_name if sale.cashier else Session.full_name
        return {
            "id": sale.id,
            "invoice_no": sale.invoice_no,
            "date": sale.created_at.strftime("%Y-%m-%d %H:%M"),
            "cashier": cashier_name or "-",
            "customer": cust.name if cust else "Walk-in",
            "subtotal": sale.subtotal,
            "discount_total": sale.discount_total,
            "tax_total": sale.tax_total,
            "grand_total": sale.grand_total,
            "paid_amount": sale.paid_amount,
            "change_amount": sale.change_amount,
            "payment_method": sale.payment_method,
            "status": sale.status,
            "items": [{"name": it.product_name, "qty": it.quantity,
                       "unit_price": it.unit_price, "line_total": it.line_total}
                      for it in sale.items],
        }

    @staticmethod
    def list_sales(limit: int = 100, status: str | None = "completed") -> list[dict]:
        with session_scope() as s:
            q = s.query(Sale)
            if status:
                q = q.filter(Sale.status == status)
            rows = q.order_by(Sale.created_at.desc()).limit(limit).all()
            return [SalesController._sale_dict(s, r) for r in rows]

    @staticmethod
    def held_bills() -> list[dict]:
        return SalesController.list_sales(limit=50, status="held")

    @staticmethod
    def resume_bill(sale_id: int) -> dict | None:
        """Load a held bill and delete it so it can be re-rung."""
        with session_scope() as s:
            sale = s.get(Sale, sale_id)
            if not sale or sale.status != "held":
                return None
            data = SalesController._sale_dict(s, sale)
            data["lines"] = [{"product_id": it.product_id, "qty": it.quantity}
                             for it in sale.items]
            s.delete(sale)
            return data

    @staticmethod
    def get_sale(sale_id: int) -> dict | None:
        with session_scope() as s:
            sale = s.get(Sale, sale_id)
            return SalesController._sale_dict(s, sale) if sale else None

    @staticmethod
    def return_sale(sale_id: int) -> tuple[bool, str]:
        """Process a full return: restock items, mark sale returned."""
        with session_scope() as s:
            sale = s.get(Sale, sale_id)
            if not sale:
                return False, "Sale not found."
            if sale.status == "returned":
                return False, "Already returned."
            for it in sale.items:
                p = s.get(Product, it.product_id)
                if p:
                    p.stock_quantity += it.quantity
                    s.add(StockMovement(product_id=p.id, change=it.quantity,
                                        reason="return", note=sale.invoice_no))
            sale.status = "returned"
        AuthController.log("return_sale", f"Returned {sale_id}")
        return True, "Return processed and stock restored."
