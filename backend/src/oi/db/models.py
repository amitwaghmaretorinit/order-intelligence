"""Relational model of the distributor: catalogue, stock, customers, contracts and orders.

Prices are per base unit (Numeric 12,4); money totals are Numeric 14,2 in AED.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

PRICE = Numeric(12, 4)
AMOUNT = Numeric(14, 2)


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    lead_time_days: Mapped[int]


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("status IN ('active', 'discontinued')", name="ck_status"),)
    sku: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    base_uom: Mapped[str] = mapped_column(String(8))
    list_price: Mapped[Decimal] = mapped_column(PRICE)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(16))


class UomConversion(Base):
    __tablename__ = "uom_conversions"
    __table_args__ = (CheckConstraint("factor > 0", name="ck_factor_positive"),)
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    uom: Mapped[str] = mapped_column(String(8), primary_key=True)
    factor: Mapped[int]


class Warehouse(Base):
    __tablename__ = "warehouses"
    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    city: Mapped[str] = mapped_column(String(80))


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (CheckConstraint("on_hand >= 0 AND reserved >= 0", name="ck_non_negative"),)
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    warehouse_code: Mapped[str] = mapped_column(ForeignKey("warehouses.code"), primary_key=True)
    on_hand: Mapped[int]
    reserved: Mapped[int]


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    tier: Mapped[str] = mapped_column(String(1))
    credit_limit: Mapped[Decimal] = mapped_column(AMOUNT)
    balance: Mapped[Decimal] = mapped_column(AMOUNT)
    payment_terms_days: Mapped[int]


class DeliveryAddress(Base):
    __tablename__ = "delivery_addresses"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    label: Mapped[str] = mapped_column(String(80))
    city: Mapped[str] = mapped_column(String(80))
    warehouse_code: Mapped[str] = mapped_column(ForeignKey("warehouses.code"))


class PriceContractRow(Base):
    __tablename__ = "price_contracts"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"))
    unit_price: Mapped[Decimal] = mapped_column(PRICE)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date] = mapped_column(Date)
    min_qty_base: Mapped[int]


class Substitute(Base):
    __tablename__ = "substitutes"
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    substitute_sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    compatible: Mapped[bool]
    note: Mapped[str] = mapped_column(String(200))


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    order_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16))
    delivery_address_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_addresses.id"))
    subtotal: Mapped[Decimal] = mapped_column(AMOUNT)
    vat: Mapped[Decimal] = mapped_column(AMOUNT)
    total: Mapped[Decimal] = mapped_column(AMOUNT)
    idempotency_key: Mapped[str | None] = mapped_column(String(64), unique=True)


class OrderLine(Base):
    __tablename__ = "order_lines"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    line_no: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"))
    qty: Mapped[int]
    uom: Mapped[str] = mapped_column(String(8))
    qty_base: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(PRICE)
    line_total: Mapped[Decimal] = mapped_column(AMOUNT)


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("draft_id", "draft_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[str] = mapped_column(String(40))
    draft_version: Mapped[int]
    approved_by: Mapped[str] = mapped_column(String(80))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
