from collections import Counter, defaultdict
from decimal import Decimal

import pytest

from oi.data.generator import SCALES, Dataset, dataset_hash, generate
from oi.domain import oracles

SMALL = SCALES["small"]


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return generate(seed=42, scale=SMALL)


def test_same_seed_gives_identical_dataset(ds: Dataset) -> None:
    assert dataset_hash(generate(seed=42, scale=SMALL)) == dataset_hash(ds)


def test_different_seed_gives_different_dataset(ds: Dataset) -> None:
    assert dataset_hash(generate(seed=7, scale=SMALL)) != dataset_hash(ds)


def test_counts_match_scale(ds: Dataset) -> None:
    t = ds.tables
    assert len(t["products"]) == SMALL.products
    assert len(t["categories"]) == SMALL.categories
    assert len(t["customers"]) == SMALL.customers
    assert len(t["warehouses"]) == SMALL.warehouses
    assert len(t["suppliers"]) == SMALL.suppliers
    assert len(t["orders"]) == SMALL.orders


def test_order_lines_average_about_four_per_order(ds: Dataset) -> None:
    ratio = len(ds.tables["order_lines"]) / len(ds.tables["orders"])
    assert 3.5 <= ratio <= 4.5


def test_order_history_spans_24_months(ds: Dataset) -> None:
    dates = [o["order_date"] for o in ds.tables["orders"]]
    assert (max(dates) - min(dates)).days >= 700


def test_ambiguous_product_names_planted(ds: Dataset) -> None:
    names = Counter(p["name"] for p in ds.tables["products"])
    assert sum(1 for n in names.values() if n >= 2) >= 10


def test_near_duplicate_sku_families_planted(ds: Dataset) -> None:
    families = Counter(p["sku"].rsplit("-", 1)[0] for p in ds.tables["products"])
    assert sum(1 for n in families.values() if n >= 2) >= 10


def test_every_product_has_ea_and_box_or_carton(ds: Dataset) -> None:
    uoms: dict[str, set[str]] = defaultdict(set)
    for c in ds.tables["uom_conversions"]:
        uoms[c["sku"]].add(c["uom"])
    assert all("EA" in u and u & {"BOX", "CTN"} for u in uoms.values())
    assert len(uoms) == SMALL.products
    assert sum(1 for u in uoms.values() if {"BOX", "CTN"} <= u) >= 50


def test_carton_is_a_whole_number_of_boxes(ds: Dataset) -> None:
    f: dict[str, dict[str, int]] = defaultdict(dict)
    for c in ds.tables["uom_conversions"]:
        f[c["sku"]][c["uom"]] = c["factor"]
    both = [u for u in f.values() if "BOX" in u and "CTN" in u]
    assert all(u["CTN"] % u["BOX"] == 0 and u["CTN"] > u["BOX"] for u in both)


def test_discontinued_products_have_compatible_substitute(ds: Dataset) -> None:
    products = {p["sku"]: p for p in ds.tables["products"]}
    discontinued = [s for s, p in products.items() if p["status"] == "discontinued"]
    assert len(discontinued) >= 0.05 * SMALL.products
    compatible = defaultdict(list)
    for s in ds.tables["substitutes"]:
        if s["compatible"]:
            compatible[s["sku"]].append(s["substitute_sku"])
    for sku in discontinued:
        subs = compatible[sku]
        assert subs, sku
        assert all(products[x]["status"] == "active" for x in subs)
        assert all(products[x]["category_id"] == products[sku]["category_id"] for x in subs)


def test_incompatible_substitutes_planted(ds: Dataset) -> None:
    assert sum(1 for s in ds.tables["substitutes"] if not s["compatible"]) >= 5


def test_stock_shortages_planted(ds: Dataset) -> None:
    inv = ds.tables["inventory"]
    short = [r for r in inv if oracles.available(r["on_hand"], r["reserved"]) == 0]
    assert len(short) >= 0.05 * len(inv)
    assert all(r["reserved"] <= r["on_hand"] for r in inv)


def test_contracts_cover_at_least_30_percent_of_customers(ds: Dataset) -> None:
    with_contract = {c["customer_id"] for c in ds.tables["price_contracts"]}
    assert len(with_contract) >= 0.3 * SMALL.customers


def test_some_contracts_expired_and_some_have_minimum_quantity(ds: Dataset) -> None:
    contracts = ds.tables["price_contracts"]
    assert any(c["valid_to"] < ds.as_of for c in contracts)
    assert any(c["min_qty_base"] > 0 for c in contracts)


def test_customers_near_credit_limit_planted(ds: Dataset) -> None:
    near = [
        c
        for c in ds.tables["customers"]
        if c["credit_limit"] - c["balance"] <= c["credit_limit"] * Decimal("0.1")
    ]
    assert len(near) >= 5


def test_every_customer_has_a_delivery_address(ds: Dataset) -> None:
    with_addr = {a["customer_id"] for a in ds.tables["delivery_addresses"]}
    assert with_addr == {c["id"] for c in ds.tables["customers"]}
    per_customer = Counter(a["customer_id"] for a in ds.tables["delivery_addresses"])
    assert sum(1 for n in per_customer.values() if n >= 2) >= 10


def test_order_lines_priced_by_oracles(ds: Dataset) -> None:
    products = {p["sku"]: p for p in ds.tables["products"]}
    contracts = defaultdict(list)
    for c in ds.tables["price_contracts"]:
        contracts[(c["customer_id"], c["sku"])].append(
            oracles.PriceContract(
                c["sku"], c["unit_price"], c["valid_from"], c["valid_to"], c["min_qty_base"]
            )
        )
    factors: dict[str, dict[str, int]] = defaultdict(dict)
    for u in ds.tables["uom_conversions"]:
        factors[u["sku"]][u["uom"]] = u["factor"]
    orders = {o["id"]: o for o in ds.tables["orders"]}
    subtotals: dict[str, Decimal] = defaultdict(Decimal)
    for line in ds.tables["order_lines"]:
        order = orders[line["order_id"]]
        qty_base = oracles.to_base_qty(line["qty"], line["uom"], factors[line["sku"]])
        price = oracles.unit_price(
            products[line["sku"]]["list_price"],
            contracts[(order["customer_id"], line["sku"])],
            order["order_date"],
            qty_base,
            sku=line["sku"],
        )
        assert line["qty_base"] == qty_base
        assert line["unit_price"] == price
        assert line["line_total"] == oracles.line_total(price, qty_base)
        subtotals[order["id"]] += line["line_total"]
    for oid, order in orders.items():
        assert order["subtotal"] == subtotals[oid]
        assert order["vat"] == oracles.vat(order["subtotal"])
        assert order["total"] == order["subtotal"] + order["vat"]


def test_some_orders_use_contract_prices(ds: Dataset) -> None:
    products = {p["sku"]: p for p in ds.tables["products"]}
    discounted = [
        ln
        for ln in ds.tables["order_lines"]
        if ln["unit_price"] < products[ln["sku"]]["list_price"]
    ]
    assert len(discounted) >= 50


def test_foreign_keys_resolve(ds: Dataset) -> None:
    t = ds.tables
    skus = {p["sku"] for p in t["products"]}
    customers = {c["id"] for c in t["customers"]}
    warehouses = {w["code"] for w in t["warehouses"]}
    addresses = {a["id"]: a["customer_id"] for a in t["delivery_addresses"]}
    assert {p["category_id"] for p in t["products"]} <= {c["id"] for c in t["categories"]}
    assert {p["supplier_id"] for p in t["products"]} <= {s["id"] for s in t["suppliers"]}
    assert {r["warehouse_code"] for r in t["inventory"]} <= warehouses
    assert {r["sku"] for r in t["order_lines"]} <= skus
    assert {o["customer_id"] for o in t["orders"]} <= customers
    assert all(addresses[o["delivery_address_id"]] == o["customer_id"] for o in t["orders"])


def test_compatible_substitutes_match_product_variant_and_colour(ds: Dataset) -> None:
    products = {p["sku"]: p for p in ds.tables["products"]}

    def spec(sku: str) -> tuple[object, ...]:
        p = products[sku]
        variant = p["attributes"]["variant"]
        base = p["name"].removesuffix(f" {variant}")
        return (p["category_id"], base, variant, p["attributes"].get("color"))

    compatible = [s for s in ds.tables["substitutes"] if s["compatible"]]
    mismatched = [s for s in compatible if spec(s["sku"]) != spec(s["substitute_sku"])]
    assert mismatched == []
    assert all(
        s["sku"].rsplit("-", 1)[0] != s["substitute_sku"].rsplit("-", 1)[0] for s in compatible
    )


# Cross-machine determinism pin. A deliberate generator change updates this value
# in review; it no longer requires touching the held-out suite.
SEED_42_SMALL_SHA256 = "3be93649d3385c85265d7c70d7245705a433bf6fb52979f4187517881689eae6"


def test_seed_42_small_dataset_hash_is_pinned() -> None:
    assert dataset_hash(generate(seed=42, scale=SMALL)) == SEED_42_SMALL_SHA256
