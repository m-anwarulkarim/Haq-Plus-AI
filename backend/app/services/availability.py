"""Stock wording shared by the AI tools and order validation. Unknown stays unknown."""

from typing import Literal

Availability = Literal["in_stock", "out_of_stock", "unknown"]


def availability(in_stock: bool | None, stock_quantity: int | None) -> Availability:
    if in_stock is False or stock_quantity == 0:
        return "out_of_stock"
    if in_stock is True or (stock_quantity is not None and stock_quantity > 0):
        return "in_stock"
    return "unknown"


def shortage(in_stock: bool | None, stock_quantity: int | None, wanted: int) -> str | None:
    """Why `wanted` units cannot be sold, or None when the sale is allowed (or stock unknown)."""
    if in_stock is False or stock_quantity == 0:
        return "is out of stock"
    if stock_quantity is not None and wanted > stock_quantity:
        return f"has only {stock_quantity} left"
    return None
