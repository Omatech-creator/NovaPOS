"""Supplier management + purchase orders."""
from __future__ import annotations

from datetime import datetime

from controllers.auth_controller import AuthController
from database.db import session_scope
from models import Product, PurchaseItem, PurchaseOrder, StockMovement, Supplier
from utils.helpers import new_po_number, safe_float, safe_int


def _sup_dict(x: Supplier) -> dict:
    return {"id": x.id, "name": x.name, "contact_person": x.contact_person or "",
            "phone": x.phone or "", "email": x.email or "",
            "address": x.address or "", "outstanding_balance": x.outstanding_balance}


class SupplierController:
    @staticmethod
    def list_suppliers(search: str = "") -> list[dict]:
        with session_scope() as s:
            q = s.query(Supplier)
            if search:
                q = q.filter(Supplier.name.ilike(f"%{search}%"))
            return [_sup_dict(x) for x in q.order_by(Supplier.name).all()]

    @staticmethod
    def save(data: dict) -> tuple[bool, str]:
        name = (data.get("name") or "").strip()
        if not name:
            return False, "Name required."
        with session_scope() as s:
            x = s.get(Supplier, data["id"]) if data.get("id") else Supplier()
            if not data.get("id"):
                s.add(x)
            x.name = name
            x.contact_person = data.get("contact_person") or ""
            x.phone = data.get("phone") or ""
            x.email = data.get("email") or ""
            x.address = data.get("address") or ""
            x.outstanding_balance = safe_float(data.get("outstanding_balance"))
        return True, "Supplier saved."

    @staticmethod
    def delete(sid: int) -> tuple[bool, str]:
        with session_scope() as s:
            x = s.get(Supplier, sid)
            if not x:
                return False, "Not found."
            s.delete(x)
        return True, "Supplier deleted."

    # ----- purchase orders ------------------------------------------------- #
    @staticmethod
    def list_orders() -> list[dict]:
        with session_scope() as s:
            rows = s.query(PurchaseOrder).order_by(
                PurchaseOrder.created_at.desc()).all()
            return [{"id": o.id, "po_number": o.po_number,
                     "supplier": o.supplier.name if o.supplier else "-",
                     "total": o.total, "paid": o.paid, "status": o.status,
                     "date": o.created_at.strftime("%Y-%m-%d")} for o in rows]

    @staticmethod
    def create_order(supplier_id: int, items: list[dict]) -> tuple[bool, str]:
        """items: [{product_id, quantity, unit_cost}]"""
        if not items:
            return False, "Add at least one item."
        with session_scope() as s:
            order = PurchaseOrder(po_number=new_po_number(),
                                  supplier_id=supplier_id, status="pending")
            total = 0.0
            for it in items:
                qty = safe_int(it.get("quantity"))
                cost = safe_float(it.get("unit_cost"))
                line = qty * cost
                total += line
                order.items.append(PurchaseItem(
                    product_id=it["product_id"], quantity=qty,
                    unit_cost=cost, line_total=line))
            order.total = round(total, 2)
            s.add(order)
        AuthController.log("create_po", f"{order.po_number} total={order.total}")
        return True, f"Purchase order {order.po_number} created."

    @staticmethod
    def receive_order(order_id: int) -> tuple[bool, str]:
        """Mark a PO received → increase stock for each line."""
        with session_scope() as s:
            order = s.get(PurchaseOrder, order_id)
            if not order:
                return False, "Order not found."
            if order.status == "received":
                return False, "Already received."
            for it in order.items:
                p = s.get(Product, it.product_id)
                if p:
                    p.stock_quantity += it.quantity
                    p.purchase_price = it.unit_cost or p.purchase_price
                    s.add(StockMovement(product_id=p.id, change=it.quantity,
                                        reason="purchase", note=order.po_number))
            order.status = "received"
        AuthController.log("receive_po", f"Received {order_id}")
        return True, "Stock received and updated."
