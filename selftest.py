"""Non-interactive smoke test: builds the real UI and visits every screen."""
import customtkinter as ctk

from controllers.auth_controller import AuthController
from controllers.product_controller import ProductController
from controllers.sales_controller import CartLine, SalesController
from database.seed import run as seed
from utils.theme import Theme

seed()
ok, msg = AuthController.authenticate("admin", "admin123")
assert ok, msg
Theme.apply("dark")

root = ctk.CTk()
root.withdraw()  # don't actually show a window

from views.main_window import MainWindow
mw = MainWindow(root, on_logout=lambda: None)
mw.pack(fill="both", expand=True)

for key in ("dashboard", "sales", "cart", "products", "customers", "suppliers",
            "inventory", "reports", "settings"):
    mw.navigate(key)
    root.update_idletasks()
    root.update()
    print(f"  visited {key}: OK")

# Exercise a real checkout through the controller.
rows, _ = ProductController.list_products(page_size=3)
lines = [CartLine(p, 2) for p in rows]
ok, msg, sale = SalesController.checkout(lines, None, "Cash", 9999.0)
assert ok, msg
print(f"  checkout OK -> {sale['invoice_no']} total={sale['grand_total']}")

# Receipt + export sanity.
from utils.receipt import build_receipt_pdf
from utils.exporter import export_csv
from controllers.report_controller import ReportController
p = build_receipt_pdf(sale, sale["items"])
print(f"  receipt: {p.name if p else 'none'}")
h, r = ReportController.sales_report("monthly")
print(f"  csv: {export_csv('selftest', h, r).name} ({len(r)} rows)")

root.destroy()
print("ALL SMOKE TESTS PASSED")
