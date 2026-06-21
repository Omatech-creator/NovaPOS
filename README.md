# 🛒 NovaPOS — Modern Point of Sale for Windows

A professional desktop POS built with **Python + CustomTkinter + SQLAlchemy/SQLite**,
following a clean **MVC architecture**. Dark/light themes, dashboard analytics,
barcode-ready sales, inventory, suppliers, reports and receipts.

---

## ✨ Features

- **Secure login** with PBKDF2 password hashing and 3 roles (Admin / Manager / Cashier),
  each with its own permission set.
- **Dashboard** — KPI tiles (today/week/month sales & profit, stock, customers…),
  a 14-day sales/profit chart (Matplotlib), recent sales and top products.
- **Sales / POS** — touch-friendly product grid, live search, **USB barcode scan**,
  cart with qty controls, tax/discount, customer & payment method, **hold/resume**,
  cancel, **receipt preview + thermal print (PDF/ESC-POS)**.
- **Customer Cart** — a clean, customer-friendly basket screen: large item cards
  with quantity steppers and a delete button, a prominent running total, **Add
  Product** picker and one-tap **Checkout**. Shares the *same live basket* as the
  Sales screen (true customer-display behaviour) via a shared cart store.
- **Products** — full CRUD, SKU/barcode, category/brand/supplier, pricing, tax,
  stock & min-stock, expiry, **CSV import/export**, **bulk price update**, pagination.
- **Customers** — CRUD, purchase history, loyalty points, store credit, membership.
- **Suppliers & Purchasing** — supplier CRUD, **purchase orders**, receive stock.
- **Inventory** — stock adjustments, movement history, low/out-of-stock & expiry alerts.
- **Reports** — Sales, Profit, Inventory, Customer, Supplier, GST/Tax, Expenses, by
  day/week/month/year, **export to PDF / Excel / CSV**.
- **Settings** — business profile, theme, **backup/restore**, user management & audit.
- **Extras** — QR/barcode generation, keyboard shortcuts, session timeout, audit logs,
  WAL + FK SQLite hardening, parameterized ORM queries (SQL-injection safe).

---

## 🚀 Quick start

```bash
cd POS_System
pip install -r requirements.txt
python main.py
```

The database is **auto-created and seeded** on first launch.

### Demo logins
| Role    | Username | Password    |
|---------|----------|-------------|
| Admin   | admin    | admin123    |
| Manager | manager  | manager123  |
| Cashier | cashier  | cashier123  |

> ⚠️ Change these in **Settings → User Management** before real use.

### 🔐 Access levels
Access is enforced at two layers: which **modules** show in the sidebar, and which
**actions** (buttons) are enabled inside a screen. Admin holds a `"*"` wildcard.

| Capability                         | Cashier (Staff) | Manager | Admin |
|------------------------------------|:---:|:---:|:---:|
| Dashboard / Sales (POS)            | ✅ | ✅ | ✅ |
| Apply discount at checkout         | ✅ | ✅ | ✅ |
| View products                      | ✅ (view-only) | ✅ | ✅ |
| Add / edit / delete products, prices, bulk, import | — | ✅ | ✅ |
| Add / edit customers               | ✅ | ✅ | ✅ |
| Delete customers                   | — | ✅ | ✅ |
| Suppliers & Purchase Orders        | — | ✅ | ✅ |
| Inventory (adjust / movements)     | — | ✅ | ✅ |
| Reports & export (PDF/Excel/CSV)   | — | ✅ | ✅ |
| Expenses / Analytics               | — | ✅ | ✅ |
| Refunds / void sales               | — | ✅ | ✅ |
| **User Management & Settings**     | — | — | ✅ |
| **Backup / Restore**               | — | — | ✅ |

Edit the matrix in [`config/settings.py`](config/settings.py) (`PERMISSIONS`):
add capability strings like `"product.delete"` to a role's set, or remove them.
Code checks it via `Session.can("product.delete")`.

---

## ⌨️ Keyboard shortcuts
`F1` Dashboard · `F2` Sales · `F3` Products · `F4` Customers · `F5` Suppliers ·
`F6` Reports · `Ctrl+F` Search · `Ctrl+P` Print · `Ctrl+S` Save

---

## 🗂 Project structure (MVC)

```
POS_System/
├── main.py                  # entry point (boot → login → main window)
├── config/settings.py       # paths, roles, permissions, theme tokens
├── database/                # engine (db.py) + seed data (seed.py)
├── models/                  # SQLAlchemy ORM entities
├── controllers/             # business logic (auth, products, sales, …)
├── views/                   # CustomTkinter screens
│   └── components/          # reusable widgets & dialogs
├── utils/                   # security, theme, barcode, receipt, exporter, backup
├── assets/  reports/  receipts/  exports/  backup/
└── requirements.txt
```

**Layering:** views call controllers; controllers own all DB access via
`session_scope()` and return plain dicts, so the UI never touches ORM sessions.

---

## 🖨 Printing & barcodes
- **USB barcode scanners** need no driver/library — they type the code into the
  Sales barcode box; press Enter to add the product.
- **Receipts** print to the default Windows printer (`os.startfile(..., "print")`),
  with an 80mm PDF and a plain-text ESC/POS fallback.
- **QR & barcode labels** are generated with `qrcode` / `python-barcode`.

---

## 🧪 Verify the build
```bash
python selftest.py     # headless: builds every screen + runs a checkout
```

## 🔁 Backup
Settings → **Backup Now** writes a consistent snapshot to `backup/`.
**Restore…** swaps the DB (restart the app afterwards). A `.prerestore` safety
copy is kept automatically.

---

## 📝 Notes / extension points
Modules such as Employees, Gift Cards, Split-payment UI, Email-receipt and
Cloud-backup have controller/model hooks in place and are designed to plug into
the existing pattern — add a controller method + a view and register it in
`views/main_window.py:NAV_ITEMS`.
