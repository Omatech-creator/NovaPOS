"""
Multi-ticket cart manager.

A real register often has several sales open at once — park one customer's
order, start another, come back later. This module models that:

  * ``Ticket``      — one open sale (its own lines, customer, discount, note).
  * ``CartManager`` — holds many tickets, tracks the active one, and delegates
                      the common basket operations to it so existing views keep
                      working unchanged.

A single ``cart`` manager instance is shared by the Sales screen and the
Customer Cart, so both always reflect the active ticket and stay in sync.
"""
from __future__ import annotations

from controllers.sales_controller import CartLine


class Ticket:
    """A single open sale."""

    def __init__(self):
        self.lines: list[CartLine] = []
        self.discount_pct: float = 0.0
        self.note: str = ""
        self.customer_id: int | None = None
        self.customer_name: str = "Walk-in"
        self._on_change = None          # set by the manager

    def _fire(self):
        if self._on_change:
            self._on_change()

    # ----- mutations ------------------------------------------------------ #
    def add_product(self, product: dict, qty: int = 1) -> tuple[bool, str]:
        for ln in self.lines:
            if ln.product_id == product["id"]:
                if ln.qty + qty > ln.max_stock:
                    return False, "Reached available stock."
                ln.qty += qty
                self._fire()
                return True, "Updated quantity."
        if product.get("stock_quantity", 0) <= 0:
            return False, "Out of stock."
        self.lines.append(CartLine(product, qty))
        self._fire()
        return True, "Added to cart."

    def change_qty(self, product_id: int, delta: int) -> None:
        for ln in self.lines:
            if ln.product_id == product_id:
                ln.qty += delta
                if ln.qty <= 0:
                    self.lines.remove(ln)
                elif ln.qty > ln.max_stock:
                    ln.qty = ln.max_stock
                break
        self._fire()

    def remove(self, product_id: int) -> None:
        self.lines = [l for l in self.lines if l.product_id != product_id]
        self._fire()

    def clear(self) -> None:
        self.lines = []
        self.discount_pct = 0.0
        self.note = ""
        self.customer_id = None
        self.customer_name = "Walk-in"
        self._fire()

    # ----- queries -------------------------------------------------------- #
    def is_empty(self) -> bool:
        return not self.lines

    def item_count(self) -> int:
        return sum(l.qty for l in self.lines)

    def totals(self) -> dict:
        return {
            "subtotal": sum(l.base for l in self.lines),
            "discount": sum(l.discount_amt for l in self.lines),
            "tax": sum(l.tax_amt for l in self.lines),
            "grand": sum(l.total for l in self.lines),
            "count": self.item_count(),
        }


class CartManager:
    """Holds multiple tickets and exposes the active one's basket API."""

    def __init__(self):
        self._subscribers: list = []
        self.tickets: list[Ticket] = []
        self.active_index: int = 0
        self._add_ticket()

    # ----- observers ------------------------------------------------------ #
    def subscribe(self, callback) -> None:
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback) -> None:
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def _notify(self) -> None:
        for cb in list(self._subscribers):
            try:
                cb()
            except Exception:
                if cb in self._subscribers:
                    self._subscribers.remove(cb)

    # ----- ticket management ---------------------------------------------- #
    def _add_ticket(self) -> Ticket:
        t = Ticket()
        t._on_change = self._notify
        self.tickets.append(t)
        return t

    @property
    def active(self) -> Ticket:
        self.active_index = max(0, min(self.active_index, len(self.tickets) - 1))
        return self.tickets[self.active_index]

    def new_ticket(self) -> None:
        self._add_ticket()
        self.active_index = len(self.tickets) - 1
        self._notify()

    def switch(self, index: int) -> None:
        if 0 <= index < len(self.tickets):
            self.active_index = index
            self._notify()

    def close_ticket(self, index: int) -> None:
        if not (0 <= index < len(self.tickets)):
            return
        del self.tickets[index]
        if not self.tickets:               # always keep at least one open
            self._add_ticket()
        self.active_index = min(self.active_index, len(self.tickets) - 1)
        self._notify()

    def count(self) -> int:
        return len(self.tickets)

    def summaries(self) -> list[dict]:
        return [{"count": t.item_count(), "total": t.totals()["grand"]}
                for t in self.tickets]

    # ----- delegated basket API (operates on the active ticket) ----------- #
    @property
    def lines(self) -> list[CartLine]:
        return self.active.lines

    def add_product(self, product: dict, qty: int = 1) -> tuple[bool, str]:
        return self.active.add_product(product, qty)

    def change_qty(self, product_id: int, delta: int) -> None:
        self.active.change_qty(product_id, delta)

    def remove(self, product_id: int) -> None:
        self.active.remove(product_id)

    def clear(self) -> None:
        self.active.clear()

    def is_empty(self) -> bool:
        return self.active.is_empty()

    def item_count(self) -> int:
        return self.active.item_count()

    def totals(self) -> dict:
        return self.active.totals()


# Process-wide manager shared by every cart-aware view.
cart = CartManager()
