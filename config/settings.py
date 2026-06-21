"""
Global configuration & constants for the POS System.

Keeps all paths, defaults and theme tokens in one place so the rest of the
application never hard-codes a path or a magic number.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
# When frozen into a portable .exe (PyInstaller) keep all data (db, exports,
# receipts, backups) next to the executable so the app is fully self-contained
# and writable; otherwise use the project root.
if getattr(sys, "frozen", False):
    BASE_DIR: Path = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

ASSETS_DIR = BASE_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
IMAGES_DIR = ASSETS_DIR / "images"
DATABASE_DIR = BASE_DIR / "database"
REPORTS_DIR = BASE_DIR / "reports"
RECEIPTS_DIR = BASE_DIR / "receipts"
EXPORTS_DIR = BASE_DIR / "exports"
BACKUP_DIR = BASE_DIR / "backup"
PRODUCT_IMAGES_DIR = IMAGES_DIR / "products"

# Make sure runtime directories exist.
for _d in (ASSETS_DIR, ICONS_DIR, IMAGES_DIR, DATABASE_DIR, REPORTS_DIR,
           RECEIPTS_DIR, EXPORTS_DIR, BACKUP_DIR, PRODUCT_IMAGES_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATABASE_DIR / "pos.db"
DB_URL = f"sqlite:///{DB_PATH}"

# --------------------------------------------------------------------------- #
# Application metadata
# --------------------------------------------------------------------------- #
APP_NAME = "NovaPOS"
APP_VERSION = "1.0.0"
APP_WINDOW_SIZE = "1280x800"
APP_MIN_SIZE = (1100, 700)

# --------------------------------------------------------------------------- #
# Business defaults (overridable from the Settings screen → stored in DB)
# --------------------------------------------------------------------------- #
DEFAULTS = {
    "business_name": "Nova Retail Store",
    "address": "123 Market Street, Cityville",
    "phone": "+1 555 0100",
    "email": "hello@novaretail.example",
    "gst_number": "GST123456789",
    "currency": "₹",
    "tax_rate": "5.0",            # default % applied to taxable items
    "invoice_footer": "Thank you for shopping with us!",
    "receipt_size": "80mm",
    "theme": "dark",
    "session_timeout_min": "30",
    "low_stock_threshold": "10",
    # Adjustable UI
    "ui_scale": "1.0",
    "font_scale": "1.0",
    "show_right_panel": "1",
    "show_status": "1",
    "show_recent": "1",
    "cart_split": "0.60",
}

# --------------------------------------------------------------------------- #
# Roles & permissions
# --------------------------------------------------------------------------- #
ROLE_ADMIN = "Admin"
ROLE_MANAGER = "Manager"
ROLE_CASHIER = "Cashier"
ROLES = (ROLE_ADMIN, ROLE_MANAGER, ROLE_CASHIER)

# Numeric rank for "at least this level" checks.
ROLE_RANK = {ROLE_CASHIER: 1, ROLE_MANAGER: 2, ROLE_ADMIN: 3}

# --------------------------------------------------------------------------- #
# Permissions = sidebar MODULES + granular ACTION capabilities, per role.
#
# Session.can(name) returns True when:
#   - the role is Admin (granted "*", i.e. everything), OR
#   - `name` is in that role's permission set.
#
# Module keys gate the sidebar/navigation; capability keys (with a dot, e.g.
# "product.delete") gate individual buttons/actions inside a screen.
# --------------------------------------------------------------------------- #
_MANAGER_PERMS = {
    # modules
    "dashboard", "sales", "cart", "products", "customers", "suppliers",
    "inventory", "purchases", "reports", "expenses", "analytics",
    # capabilities
    "product.create", "product.edit", "product.delete", "product.bulk",
    "product.import", "product.export", "price.edit",
    "customer.create", "customer.edit", "customer.delete",
    "inventory.adjust", "purchase.create", "purchase.receive",
    "report.export", "sale.discount", "sale.refund", "sale.void",
}

_CASHIER_PERMS = {
    # modules — cashier sells and looks things up, nothing back-office
    "dashboard", "sales", "cart", "products", "customers",
    # capabilities — sell, apply discounts, add/edit customers; everything else denied
    "sale.discount", "customer.create", "customer.edit",
}

PERMISSIONS = {
    ROLE_ADMIN: {"*"},          # Admin can do everything
    ROLE_MANAGER: _MANAGER_PERMS,
    ROLE_CASHIER: _CASHIER_PERMS,
}

# --------------------------------------------------------------------------- #
# Theme tokens — consumed by utils.theme
# --------------------------------------------------------------------------- #
COLORS = {
    # Premium dark theme — enterprise POS palette.
    "dark": {
        "bg": "#0B1220",          # app background
        "surface": "#151C2D",     # secondary panels
        "surface_alt": "#1D2435", # cards
        "card": "#1D2435",
        "hover": "#232C40",       # hover elevation
        "sidebar": "#0D1424",     # slim rail
        "primary": "#4F7CFF",
        "primary_hover": "#3D68E6",
        "glow": "#26345C",        # soft glow behind active nav
        "accent": "#22C55E",      # success green
        "accent_hover": "#1FB458",
        "danger": "#EF4444",
        "warning": "#F59E0B",
        "info": "#38BDF8",
        "violet": "#A855F7",
        "text": "#FFFFFF",
        "text_muted": "#9CA3AF",
        "border": "#222C40",      # ≈ rgba(255,255,255,0.08) over the bg
    },
    "light": {
        "bg": "#F4F6FB",
        "surface": "#FFFFFF",
        "surface_alt": "#FFFFFF",
        "card": "#FFFFFF",
        "hover": "#EEF2FB",
        "sidebar": "#FFFFFF",
        "primary": "#4F7CFF",
        "primary_hover": "#3D68E6",
        "glow": "#E2E9FF",
        "accent": "#16A34A",
        "accent_hover": "#15893F",
        "danger": "#DC2626",
        "warning": "#D97706",
        "info": "#0284C7",
        "violet": "#7C3AED",
        "text": "#0F172A",
        "text_muted": "#64748B",
        "border": "#E2E6EE",
    },
}

PAGE_SIZE = 25  # rows per page for paginated tables
