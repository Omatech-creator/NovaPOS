"""Product / catalogue business logic: CRUD, search, import/export, bulk update."""
from __future__ import annotations

import csv
from datetime import date, datetime

from sqlalchemy import or_

from database.db import session_scope
from models import Brand, Category, Product, StockMovement, Supplier
from utils.helpers import safe_float, safe_int


def _to_dict(p: Product) -> dict:
    return {
        "id": p.id, "name": p.name, "sku": p.sku, "barcode": p.barcode,
        "category": p.category.name if p.category else "",
        "category_id": p.category_id,
        "brand": p.brand.name if p.brand else "",
        "brand_id": p.brand_id,
        "supplier": p.supplier.name if p.supplier else "",
        "supplier_id": p.supplier_id,
        "purchase_price": p.purchase_price, "selling_price": p.selling_price,
        "discount": p.discount, "tax": p.tax,
        "stock_quantity": p.stock_quantity, "min_stock": p.min_stock,
        "expiry_date": p.expiry_date.isoformat() if p.expiry_date else "",
        "image_path": p.image_path or "",
        "low_stock": p.is_low_stock, "active": p.active,
    }


class ProductController:
    @staticmethod
    def list_products(search: str = "", page: int = 1, page_size: int = 25,
                      category_id: int | None = None) -> tuple[list[dict], int]:
        with session_scope() as s:
            q = s.query(Product).filter(Product.active.is_(True))
            if search:
                like = f"%{search}%"
                q = q.filter(or_(Product.name.ilike(like),
                                 Product.sku.ilike(like),
                                 Product.barcode.ilike(like)))
            if category_id:
                q = q.filter(Product.category_id == category_id)
            total = q.count()
            rows = (q.order_by(Product.name)
                    .offset((page - 1) * page_size).limit(page_size).all())
            return [_to_dict(p) for p in rows], total

    @staticmethod
    def get_by_barcode(code: str) -> dict | None:
        with session_scope() as s:
            p = (s.query(Product)
                 .filter(or_(Product.barcode == code, Product.sku == code))
                 .first())
            return _to_dict(p) if p else None

    @staticmethod
    def get(product_id: int) -> dict | None:
        with session_scope() as s:
            p = s.get(Product, product_id)
            return _to_dict(p) if p else None

    @staticmethod
    def save(data: dict) -> tuple[bool, str]:
        """Create or update depending on presence of data['id']."""
        with session_scope() as s:
            if data.get("id"):
                p = s.get(Product, data["id"])
                if not p:
                    return False, "Product not found."
            else:
                p = Product()
                s.add(p)

            # uniqueness checks for sku / barcode
            for field in ("sku", "barcode"):
                val = (data.get(field) or "").strip()
                if val:
                    clash = (s.query(Product)
                             .filter(getattr(Product, field) == val,
                                     Product.id != (data.get("id") or 0))
                             .first())
                    if clash:
                        return False, f"{field.upper()} '{val}' already in use."

            p.name = (data.get("name") or "").strip()
            if not p.name:
                return False, "Name is required."
            p.sku = (data.get("sku") or "").strip() or None
            p.barcode = (data.get("barcode") or "").strip() or None
            p.category_id = data.get("category_id") or None
            p.brand_id = data.get("brand_id") or None
            p.supplier_id = data.get("supplier_id") or None
            p.purchase_price = safe_float(data.get("purchase_price"))
            p.selling_price = safe_float(data.get("selling_price"))
            p.discount = safe_float(data.get("discount"))
            p.tax = safe_float(data.get("tax"))
            p.stock_quantity = safe_int(data.get("stock_quantity"))
            p.min_stock = safe_int(data.get("min_stock"), 10)
            p.image_path = data.get("image_path") or None
            exp = data.get("expiry_date")
            if exp:
                try:
                    p.expiry_date = datetime.strptime(exp, "%Y-%m-%d").date()
                except ValueError:
                    p.expiry_date = None
            else:
                p.expiry_date = None
        return True, "Product saved."

    @staticmethod
    def delete(product_id: int) -> tuple[bool, str]:
        """Soft-delete to preserve sales history integrity."""
        with session_scope() as s:
            p = s.get(Product, product_id)
            if not p:
                return False, "Product not found."
            p.active = False
        return True, "Product deleted."

    @staticmethod
    def bulk_price_update(category_id: int | None, pct: float) -> int:
        """Increase selling price by *pct* for a category (or all). Returns count."""
        with session_scope() as s:
            q = s.query(Product).filter(Product.active.is_(True))
            if category_id:
                q = q.filter(Product.category_id == category_id)
            rows = q.all()
            for p in rows:
                p.selling_price = round(p.selling_price * (1 + pct / 100.0), 2)
            return len(rows)

    # ----- reference data -------------------------------------------------- #
    @staticmethod
    def categories() -> list[dict]:
        with session_scope() as s:
            return [{"id": c.id, "name": c.name}
                    for c in s.query(Category).order_by(Category.name)]

    @staticmethod
    def brands() -> list[dict]:
        with session_scope() as s:
            return [{"id": b.id, "name": b.name}
                    for b in s.query(Brand).order_by(Brand.name)]

    @staticmethod
    def suppliers() -> list[dict]:
        with session_scope() as s:
            return [{"id": x.id, "name": x.name}
                    for x in s.query(Supplier).order_by(Supplier.name)]

    @staticmethod
    def add_category(name: str) -> tuple[bool, str]:
        name = name.strip()
        if not name:
            return False, "Name required."
        with session_scope() as s:
            if s.query(Category).filter_by(name=name).first():
                return False, "Already exists."
            s.add(Category(name=name))
        return True, "Category added."

    # ----- import / export ------------------------------------------------- #
    @staticmethod
    def export_csv(path: str) -> int:
        rows, _ = ProductController.list_products(page_size=100000)
        headers = ["name", "sku", "barcode", "category", "brand", "supplier",
                   "purchase_price", "selling_price", "discount", "tax",
                   "stock_quantity", "min_stock", "expiry_date"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        return len(rows)

    @staticmethod
    def import_csv(path: str) -> tuple[int, int]:
        """Returns (imported, skipped)."""
        imported = skipped = 0
        with session_scope() as s:
            cat_map = {c.name.lower(): c.id for c in s.query(Category).all()}
            with open(path, newline="", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    name = (row.get("name") or "").strip()
                    if not name:
                        skipped += 1
                        continue
                    cat_name = (row.get("category") or "").strip()
                    cat_id = cat_map.get(cat_name.lower())
                    if cat_name and not cat_id:
                        cat = Category(name=cat_name)
                        s.add(cat)
                        s.flush()
                        cat_id = cat.id
                        cat_map[cat_name.lower()] = cat_id
                    s.add(Product(
                        name=name, sku=(row.get("sku") or None),
                        barcode=(row.get("barcode") or None), category_id=cat_id,
                        purchase_price=safe_float(row.get("purchase_price")),
                        selling_price=safe_float(row.get("selling_price")),
                        discount=safe_float(row.get("discount")),
                        tax=safe_float(row.get("tax")),
                        stock_quantity=safe_int(row.get("stock_quantity")),
                        min_stock=safe_int(row.get("min_stock"), 10),
                    ))
                    imported += 1
        return imported, skipped
