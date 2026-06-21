"""
All ORM entities for the POS system.

Grouped in a single module so relationships resolve cleanly without import
juggling. Each class maps to one table and stays free of UI / business logic.
"""
from __future__ import annotations

from datetime import datetime, date

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .base import Base, TimestampMixin


# --------------------------------------------------------------------------- #
# Users / security
# --------------------------------------------------------------------------- #
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(60), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="Cashier")
    email = Column(String(120))
    phone = Column(String(40))
    active = Column(Boolean, default=True)
    last_login = Column(DateTime)

    sales = relationship("Sale", back_populates="cashier")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    username = Column(String(60))
    action = Column(String(120), nullable=False)
    details = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


# --------------------------------------------------------------------------- #
# Catalogue
# --------------------------------------------------------------------------- #
class Category(Base, TimestampMixin):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    description = Column(String(255))

    products = relationship("Product", back_populates="category")


class Brand(Base, TimestampMixin):
    __tablename__ = "brands"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)

    products = relationship("Product", back_populates="brand")


class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    contact_person = Column(String(120))
    phone = Column(String(40))
    email = Column(String(120))
    address = Column(String(255))
    outstanding_balance = Column(Float, default=0.0)

    products = relationship("Product", back_populates="supplier")
    purchase_orders = relationship("PurchaseOrder", back_populates="supplier")


class Product(Base, TimestampMixin):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False, index=True)
    sku = Column(String(60), unique=True, index=True)
    barcode = Column(String(60), unique=True, index=True)
    image_path = Column(String(255))

    category_id = Column(Integer, ForeignKey("categories.id"))
    brand_id = Column(Integer, ForeignKey("brands.id"))
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))

    purchase_price = Column(Float, default=0.0)
    selling_price = Column(Float, default=0.0)
    discount = Column(Float, default=0.0)          # percentage
    tax = Column(Float, default=0.0)               # percentage
    stock_quantity = Column(Integer, default=0)
    min_stock = Column(Integer, default=10)
    expiry_date = Column(Date)
    active = Column(Boolean, default=True)

    category = relationship("Category", back_populates="products")
    brand = relationship("Brand", back_populates="products")
    supplier = relationship("Supplier", back_populates="products")

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= (self.min_stock or 0)

    @property
    def is_expired(self) -> bool:
        return bool(self.expiry_date and self.expiry_date < date.today())


# --------------------------------------------------------------------------- #
# Customers
# --------------------------------------------------------------------------- #
class Customer(Base, TimestampMixin):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    phone = Column(String(40), index=True)
    email = Column(String(120))
    address = Column(String(255))
    reward_points = Column(Integer, default=0)
    store_credit = Column(Float, default=0.0)
    membership = Column(String(30), default="Regular")   # Regular/Silver/Gold

    sales = relationship("Sale", back_populates="customer")


# --------------------------------------------------------------------------- #
# Sales
# --------------------------------------------------------------------------- #
class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True)
    invoice_no = Column(String(40), unique=True, nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    cashier_id = Column(Integer, ForeignKey("users.id"))

    subtotal = Column(Float, default=0.0)
    discount_total = Column(Float, default=0.0)
    tax_total = Column(Float, default=0.0)
    grand_total = Column(Float, default=0.0)
    paid_amount = Column(Float, default=0.0)
    change_amount = Column(Float, default=0.0)
    profit = Column(Float, default=0.0)

    payment_method = Column(String(30), default="Cash")   # Cash/Card/UPI/Wallet/Split
    status = Column(String(20), default="completed")       # completed/held/returned
    note = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    customer = relationship("Customer", back_populates="sales")
    cashier = relationship("User", back_populates="sales")
    items = relationship("SaleItem", back_populates="sale",
                         cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True)
    sale_id = Column(Integer, ForeignKey("sales.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    product_name = Column(String(160))     # snapshot at sale time
    quantity = Column(Integer, default=1)
    unit_price = Column(Float, default=0.0)
    unit_cost = Column(Float, default=0.0)
    discount = Column(Float, default=0.0)
    tax = Column(Float, default=0.0)
    line_total = Column(Float, default=0.0)

    sale = relationship("Sale", back_populates="items")
    product = relationship("Product")


# --------------------------------------------------------------------------- #
# Purchasing
# --------------------------------------------------------------------------- #
class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True)
    po_number = Column(String(40), unique=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    total = Column(Float, default=0.0)
    paid = Column(Float, default=0.0)
    status = Column(String(20), default="pending")    # pending/received/cancelled
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    supplier = relationship("Supplier", back_populates="purchase_orders")
    items = relationship("PurchaseItem", back_populates="order",
                         cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("purchase_orders.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer, default=0)
    unit_cost = Column(Float, default=0.0)
    line_total = Column(Float, default=0.0)

    order = relationship("PurchaseOrder", back_populates="items")
    product = relationship("Product")


# --------------------------------------------------------------------------- #
# Inventory movements
# --------------------------------------------------------------------------- #
class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    change = Column(Integer, default=0)             # +in / -out
    reason = Column(String(60))                     # sale/purchase/adjustment/return
    note = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    product = relationship("Product")


# --------------------------------------------------------------------------- #
# Expenses
# --------------------------------------------------------------------------- #
class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True)
    title = Column(String(160), nullable=False)
    category = Column(String(80))
    amount = Column(Float, default=0.0)
    note = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


# --------------------------------------------------------------------------- #
# Key/value settings
# --------------------------------------------------------------------------- #
class Setting(Base):
    __tablename__ = "settings"

    key = Column(String(60), primary_key=True)
    value = Column(Text)
