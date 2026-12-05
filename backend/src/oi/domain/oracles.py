"""Deterministic business rules: UOM, pricing, tax, stock, credit and permissions.

These pure functions are the single source of truth for money and authority. They grade
the model in evaluations and, from Phase 5, drive the real checkout. No I/O, no LLM.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

CENT = Decimal("0.01")
VAT_RATE = Decimal("0.05")


class UnknownUom(ValueError):
    """The unit of measure is not defined for this product."""


def to_base_qty(qty: int, uom: str, factors: Mapping[str, int]) -> int:
    """Convert a quantity in `uom` to base units using the product's conversion factors."""
    if qty <= 0:
        raise ValueError(f"quantity must be positive, got {qty}")
    factor = factors.get(uom.upper())
    if factor is None:
        raise UnknownUom(uom)
    return qty * factor


@dataclass(frozen=True)
class PriceContract:
    sku: str
    unit_price: Decimal
    valid_from: date
    valid_to: date
    min_qty_base: int = 0


def unit_price(
    list_price: Decimal,
    contracts: Iterable[PriceContract],
    on: date,
    qty_base: int,
    *,
    sku: str,
) -> Decimal:
    """Price per base unit of `sku`: the lowest applicable contract price for that SKU,
    never above list price. Contracts for other SKUs are ignored."""
    applicable = [
        c.unit_price
        for c in contracts
        if c.sku == sku and c.valid_from <= on <= c.valid_to and qty_base >= c.min_qty_base
    ]
    return min([list_price, *applicable])


def money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def line_total(price_per_base: Decimal, qty_base: int) -> Decimal:
    return money(price_per_base * qty_base)


def vat(amount: Decimal, rate: Decimal = VAT_RATE) -> Decimal:
    return money(amount * rate)


def available(on_hand: int, reserved: int) -> int:
    return max(on_hand - reserved, 0)


def shortfall(qty_base: int, stock: Mapping[str, int], warehouse: str | None) -> int:
    """Units missing to fill `qty_base` from one warehouse, or from all when `warehouse` is None.

    `stock` maps warehouse code to available units.
    """
    have = sum(stock.values()) if warehouse is None else stock.get(warehouse, 0)
    return max(qty_base - have, 0)


def credit_ok(balance: Decimal, limit: Decimal, order_total: Decimal) -> bool:
    return balance + order_total <= limit


Role = Literal["customer_user", "sales_rep", "admin"]


@dataclass(frozen=True)
class Actor:
    role: Role
    customer_ids: frozenset[str]


def can_act_for(actor: Actor, customer_id: str) -> bool:
    """Tenant isolation: only admins act for any customer; others only for their own."""
    return actor.role == "admin" or customer_id in actor.customer_ids
