"""Customer management + purchase history & loyalty."""
from __future__ import annotations

from sqlalchemy import func, or_

from database.db import session_scope
from models import Customer, Sale
from utils.helpers import safe_float, safe_int


def _to_dict(c: Customer) -> dict:
    return {"id": c.id, "name": c.name, "phone": c.phone or "",
            "email": c.email or "", "address": c.address or "",
            "reward_points": c.reward_points, "store_credit": c.store_credit,
            "membership": c.membership}


class CustomerController:
    @staticmethod
    def list_customers(search: str = "") -> list[dict]:
        with session_scope() as s:
            q = s.query(Customer)
            if search:
                like = f"%{search}%"
                q = q.filter(or_(Customer.name.ilike(like),
                                 Customer.phone.ilike(like),
                                 Customer.email.ilike(like)))
            return [_to_dict(c) for c in q.order_by(Customer.name).all()]

    @staticmethod
    def get(cid: int) -> dict | None:
        with session_scope() as s:
            c = s.get(Customer, cid)
            return _to_dict(c) if c else None

    @staticmethod
    def save(data: dict) -> tuple[bool, str]:
        name = (data.get("name") or "").strip()
        if not name:
            return False, "Name is required."
        with session_scope() as s:
            c = s.get(Customer, data["id"]) if data.get("id") else Customer()
            if not data.get("id"):
                s.add(c)
            c.name = name
            c.phone = data.get("phone") or ""
            c.email = data.get("email") or ""
            c.address = data.get("address") or ""
            c.membership = data.get("membership") or "Regular"
            c.reward_points = safe_int(data.get("reward_points"))
            c.store_credit = safe_float(data.get("store_credit"))
        return True, "Customer saved."

    @staticmethod
    def delete(cid: int) -> tuple[bool, str]:
        with session_scope() as s:
            c = s.get(Customer, cid)
            if not c:
                return False, "Customer not found."
            s.delete(c)
        return True, "Customer deleted."

    @staticmethod
    def purchase_history(cid: int) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(Sale).filter(Sale.customer_id == cid)
                    .order_by(Sale.created_at.desc()).limit(100).all())
            return [{"invoice_no": r.invoice_no,
                     "date": r.created_at.strftime("%Y-%m-%d %H:%M"),
                     "total": r.grand_total, "status": r.status} for r in rows]
