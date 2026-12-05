"""Seeded synthetic dataset for a UAE B2B wholesale distributor.

Only `random.Random(seed)` drives choices, so a seed yields the same data on every
machine. Edge cases the later phases test are planted on purpose: ambiguous names,
near-duplicate SKU families, BOX/CTN conversions, discontinued products with
substitutes, incompatible substitutes, stock shortages, contract prices (current,
expired, minimum-quantity) and customers close to their credit limit.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from oi.domain import oracles

Row = dict[str, Any]

AS_OF = date(2026, 11, 30)  # fixed reference date: never "today", or data would drift
HISTORY_DAYS = 730


@dataclass(frozen=True)
class Scale:
    products: int
    categories: int
    customers: int
    warehouses: int
    suppliers: int
    orders: int


SCALES = {
    "small": Scale(
        products=500, categories=20, customers=50, warehouses=2, suppliers=10, orders=1_000
    ),
    "full": Scale(
        products=5_000, categories=20, customers=500, warehouses=5, suppliers=50, orders=25_000
    ),
}

TABLE_ORDER = (
    "categories",
    "suppliers",
    "warehouses",
    "products",
    "uom_conversions",
    "inventory",
    "substitutes",
    "customers",
    "delivery_addresses",
    "price_contracts",
    "orders",
    "order_lines",
)


@dataclass(frozen=True)
class CategorySpec:
    name: str
    prefix: str
    bases: tuple[str, ...]
    variants: tuple[str, ...]
    box_sizes: tuple[int, ...]
    price: tuple[float, float]  # AED per base unit (EA)
    colors: tuple[str, ...] = ()


CATEGORIES = (
    CategorySpec(
        "Gloves",
        "GLV",
        (
            "Nitrile Gloves Powder-Free",
            "Latex Gloves",
            "Vinyl Gloves",
            "Nitrile Gloves Heavy Duty",
            "Food Handling Gloves",
        ),
        ("S", "M", "L", "XL"),
        (100, 200),
        (0.05, 0.30),
        ("Blue", "Black", "White", "Clear"),
    ),
    CategorySpec(
        "Hand Hygiene",
        "HND",
        (
            "Hand Sanitizer Gel 70%",
            "Foam Hand Soap",
            "Antibacterial Liquid Soap",
            "Hand Sanitizer Spray",
        ),
        ("500 ml", "1 L", "5 L"),
        (6, 12),
        (4.0, 60.0),
    ),
    CategorySpec(
        "Tissue & Paper",
        "TIS",
        (
            "Toilet Tissue Roll 2-Ply",
            "Jumbo Toilet Roll",
            "Facial Tissue Box",
            "Kitchen Towel Roll",
            "Centre-Pull Roll",
        ),
        ("Standard", "Premium"),
        (12, 24, 48),
        (0.8, 12.0),
    ),
    CategorySpec(
        "Cleaning Chemicals",
        "CHM",
        ("Multi-Surface Cleaner", "Floor Degreaser", "Glass Cleaner", "Bleach", "Oven Cleaner"),
        ("1 L", "5 L", "20 L"),
        (4, 6, 12),
        (6.0, 140.0),
    ),
    CategorySpec(
        "Trash Bags",
        "BAG",
        ("Garbage Bags", "Clear Bin Liners", "Heavy Duty Refuse Sacks", "Compostable Bin Bags"),
        ("30 L", "60 L", "120 L"),
        (50, 100),
        (0.08, 0.9),
        ("Black", "Clear", "Green"),
    ),
    CategorySpec(
        "Food Containers",
        "CON",
        ("Microwave Container", "Aluminium Foil Container", "Kraft Salad Bowl", "Hinged Clamshell"),
        ("500 ml", "750 ml", "1000 ml"),
        (50, 100, 250),
        (0.15, 1.2),
    ),
    CategorySpec(
        "Cups & Lids",
        "CUP",
        ("Paper Hot Cup", "Double-Wall Coffee Cup", "PET Cold Cup", "Sip Lid"),
        ("8 oz", "12 oz", "16 oz"),
        (50, 100),
        (0.08, 0.6),
    ),
    CategorySpec(
        "Cutlery",
        "CUT",
        ("Wooden Fork", "Wooden Spoon", "Plastic Knife Heavy Duty", "Cutlery Kit"),
        ("Standard", "Wrapped"),
        (100, 500),
        (0.03, 0.4),
    ),
    CategorySpec(
        "Napkins",
        "NAP",
        ("Dinner Napkin 2-Ply", "Cocktail Napkin", "Dispenser Napkin"),
        ("White", "Black", "Kraft"),
        (100, 250, 500),
        (0.01, 0.12),
    ),
    CategorySpec(
        "Aprons & Apparel",
        "APR",
        ("Disposable Apron", "Hair Net", "Beard Net", "Shoe Cover"),
        ("Blue", "White"),
        (100,),
        (0.05, 0.5),
    ),
    CategorySpec(
        "Masks & Respirators",
        "MSK",
        ("3-Ply Face Mask", "KN95 Respirator", "FFP2 Respirator"),
        ("Adult", "Child"),
        (20, 50),
        (0.1, 2.5),
    ),
    CategorySpec(
        "Mops & Brooms",
        "MOP",
        ("Microfibre Mop Head", "Kentucky Mop", "Indoor Broom", "Squeegee"),
        ("Small", "Large"),
        (6, 12),
        (8.0, 60.0),
    ),
    CategorySpec(
        "Dispensers",
        "DSP",
        ("Soap Dispenser", "Toilet Roll Dispenser", "Paper Towel Dispenser", "Sanitizer Station"),
        ("White", "Stainless"),
        (2, 4),
        (35.0, 400.0),
    ),
    CategorySpec(
        "Foil & Wrap",
        "FOL",
        ("Aluminium Foil Roll", "Cling Film Roll", "Baking Paper Roll"),
        ("30 cm", "45 cm"),
        (6,),
        (12.0, 90.0),
    ),
    CategorySpec(
        "Labels",
        "LBL",
        ("Day Dot Label", "Allergen Label", "Shipping Label"),
        ("Roll 500", "Roll 1000"),
        (10,),
        (6.0, 40.0),
    ),
    CategorySpec(
        "Batteries",
        "BAT",
        ("Alkaline Battery AA", "Alkaline Battery AAA", "Lithium Coin Cell"),
        ("Standard", "Industrial"),
        (24, 40),
        (0.6, 4.0),
    ),
    CategorySpec(
        "Light Bulbs",
        "LGT",
        ("LED Bulb E27", "LED Tube T8", "LED Panel"),
        ("Warm White", "Cool White"),
        (10, 20),
        (6.0, 80.0),
    ),
    CategorySpec(
        "Office Paper",
        "PAP",
        ("Copy Paper A4 80gsm", "Copy Paper A3", "Thermal Receipt Roll"),
        ("White", "Recycled"),
        (5, 10, 50),
        (0.5, 25.0),
    ),
    CategorySpec(
        "First Aid",
        "FAD",
        ("Blue Detectable Plaster", "Burn Gel Sachet", "First Aid Kit"),
        ("Small", "Large"),
        (10, 100),
        (0.1, 120.0),
    ),
    CategorySpec(
        "Safety Signs",
        "SGN",
        ("Wet Floor Sign", "Fire Exit Sign", "No Smoking Sign"),
        ("Plastic", "Vinyl"),
        (2, 5),
        (8.0, 70.0),
    ),
)

WAREHOUSES = (
    ("DXB", "Dubai Central", "Dubai"),
    ("AUH", "Abu Dhabi Mussafah", "Abu Dhabi"),
    ("SHJ", "Sharjah Industrial", "Sharjah"),
    ("RAK", "Ras Al Khaimah", "Ras Al Khaimah"),
    ("AAN", "Al Ain", "Al Ain"),
)

SUPPLIER_FIRST = (
    "Gulf",
    "Emirates",
    "Falcon",
    "Oasis",
    "Desert",
    "Pearl",
    "Marina",
    "Crescent",
    "Horizon",
    "Atlas",
)
SUPPLIER_LAST = ("Supplies", "Trading", "Industries", "Distribution", "Packaging")
CUSTOMER_FIRST = (
    "Al Noor",
    "Blue Lagoon",
    "Spice Route",
    "Harbour",
    "Saffron",
    "Palm Grove",
    "Cedar",
    "Olive Tree",
    "Sunrise",
    "Golden Fork",
    "Zaatar",
    "Corniche",
)
CUSTOMER_TYPE = (
    "Restaurant",
    "Catering",
    "Hotel",
    "Cafe",
    "Clinic",
    "Facility Services",
    "School",
    "Bakery",
    "Supermarket",
)
ADDRESS_LABELS = ("Main kitchen", "Second warehouse", "Head office")
CREDIT_BY_TIER = {"A": 200_000, "B": 75_000, "C": 25_000}


@dataclass
class Dataset:
    seed: int
    scale: Scale
    as_of: date
    tables: dict[str, list[Row]] = field(default_factory=dict)


def _price(x: float) -> Decimal:
    return Decimal(f"{x:.4f}")


def _amount(x: float) -> Decimal:
    return oracles.money(Decimal(f"{x:.4f}"))


def generate(seed: int = 42, scale: Scale = SCALES["small"]) -> Dataset:
    rng = random.Random(seed)
    t: dict[str, list[Row]] = {name: [] for name in TABLE_ORDER}
    specs = CATEGORIES[: scale.categories]

    t["categories"] = [{"id": i + 1, "name": s.name} for i, s in enumerate(specs)]
    supplier_names = [f"{a} {b}" for a in SUPPLIER_FIRST for b in SUPPLIER_LAST]
    rng.shuffle(supplier_names)
    t["suppliers"] = [
        {
            "id": i + 1,
            "name": supplier_names[i % len(supplier_names)]
            + ("" if i < len(supplier_names) else f" {i // len(supplier_names) + 1}"),
            "lead_time_days": rng.randint(2, 21),
        }
        for i in range(scale.suppliers)
    ]
    warehouses = WAREHOUSES[: scale.warehouses]
    t["warehouses"] = [{"code": c, "name": n, "city": city} for c, n, city in warehouses]

    # Products: families of 1-3 size/variant siblings, round-robin over categories.
    family_of: dict[str, str] = {}
    spec_key: dict[str, tuple[int, str, str, str | None]] = {}
    earlier: dict[int, list[tuple[str, str | None, list[int], int]]] = defaultdict(list)
    family_no = 0
    while len(t["products"]) < scale.products:
        cat_idx = family_no % len(specs)
        spec = specs[cat_idx]
        family_no += 1
        if earlier[cat_idx] and rng.random() < 0.2:
            # Same product line from another supplier: an equivalent for substitutions.
            base, color, variant_idx, original = rng.choice(earlier[cat_idx])
            supplier = rng.choice([s for s in t["suppliers"] if s["id"] != original])
        else:
            base = rng.choice(spec.bases)
            supplier = rng.choice(t["suppliers"])
            color = rng.choice(spec.colors) if spec.colors else None
            k = rng.randint(1, min(3, len(spec.variants)))
            variant_idx = sorted(rng.sample(range(len(spec.variants)), k))
        earlier[cat_idx].append((base, color, variant_idx, supplier["id"]))
        family = f"{spec.prefix}-{family_no:04d}"
        for vi in variant_idx:
            if len(t["products"]) >= scale.products:
                break
            variant = spec.variants[vi]
            sku = f"{family}-{vi + 1}"
            box = rng.choice(spec.box_sizes)
            brand = supplier["name"].split()[0]
            attrs: dict[str, Any] = {"brand": brand, "variant": variant, "pack_size": box}
            if color:
                attrs["color"] = color
            desc = f"{base}, {variant}" + (f", {color.lower()}" if color else "")
            desc += f". {brand} brand. {box} per box."
            t["products"].append(
                {
                    "sku": sku,
                    "name": f"{base} {variant}",
                    "description": desc,
                    "category_id": cat_idx + 1,
                    "supplier_id": supplier["id"],
                    "base_uom": "EA",
                    "list_price": _price(rng.uniform(*spec.price)),
                    "attributes": attrs,
                    "status": "active",
                }
            )
            family_of[sku] = family
            spec_key[sku] = (cat_idx + 1, base, variant, color)
            t["uom_conversions"].append({"sku": sku, "uom": "EA", "factor": 1})
            t["uom_conversions"].append({"sku": sku, "uom": "BOX", "factor": box})
            if rng.random() < 0.4:
                t["uom_conversions"].append(
                    {"sku": sku, "uom": "CTN", "factor": box * rng.choice((5, 10, 20))}
                )

    products = t["products"]
    by_category: dict[int, list[Row]] = defaultdict(list)
    for p in products:
        by_category[p["category_id"]].append(p)

    # Discontinued products (7 %), each with an active equivalent from another family:
    # same category, product line, variant and colour.
    def equivalents(p: Row) -> list[Row]:
        return [
            q
            for q in by_category[p["category_id"]]
            if spec_key[q["sku"]] == spec_key[p["sku"]]
            and family_of[q["sku"]] != family_of[p["sku"]]
            and q["status"] == "active"
        ]

    candidates = [p for p in products if equivalents(p)]
    rng.shuffle(candidates)
    target = max(1, round(0.07 * len(products)))
    discontinued: list[Row] = []
    for p in candidates:
        if len(discontinued) >= target:
            break
        if equivalents(p):  # re-check: an earlier pick may have used up the last one
            p["status"] = "discontinued"
            discontinued.append(p)
    sub_keys: set[tuple[str, str]] = set()

    def add_sub(sku: str, sub: str, compatible: bool, note: str) -> None:
        if sku != sub and (sku, sub) not in sub_keys:
            sub_keys.add((sku, sub))
            t["substitutes"].append(
                {"sku": sku, "substitute_sku": sub, "compatible": compatible, "note": note}
            )

    for p in discontinued:
        add_sub(p["sku"], equivalents(p)[0]["sku"], True, "Equivalent product, same specification")
    # Incompatible pairs: same category, different variant (size, volume, colour).
    for p in rng.sample(products, max(5, len(products) // 40)):
        others = [
            q
            for q in by_category[p["category_id"]]
            if q["attributes"]["variant"] != p["attributes"]["variant"]
        ]
        if others:
            add_sub(
                p["sku"],
                rng.choice(others)["sku"],
                False,
                "Different specification; not interchangeable",
            )

    # Inventory: every product in every warehouse; ~8 % of active rows short.
    for p in products:
        for code, _, _ in warehouses:
            if p["status"] == "discontinued":
                on_hand = rng.randint(0, 20)
                reserved = on_hand if rng.random() < 0.5 else 0
            elif rng.random() < 0.08:
                on_hand = rng.randint(0, 40)
                reserved = on_hand
            else:
                on_hand = rng.randint(50, 5_000)
                reserved = rng.randint(0, on_hand // 10)
            t["inventory"].append(
                {"sku": p["sku"], "warehouse_code": code, "on_hand": on_hand, "reserved": reserved}
            )

    # Customers, with a few planted close to their credit limit.
    city_wh = {city: code for code, _, city in warehouses}
    cities = [city for _, _, city in warehouses]
    names = [f"{a} {b} {c}" for a in CUSTOMER_FIRST for b in CUSTOMER_TYPE for c in cities]
    rng.shuffle(names)
    near_limit = max(5, scale.customers // 25)
    for i in range(scale.customers):
        tier = rng.choices(("A", "B", "C"), weights=(1, 3, 6))[0]
        limit = Decimal(CREDIT_BY_TIER[tier] + rng.randint(-5, 5) * 1_000)
        used = rng.uniform(0.91, 0.99) if i < near_limit else rng.uniform(0.0, 0.7)
        t["customers"].append(
            {
                "id": f"C{i + 1:04d}",
                "name": names[i % len(names)],
                "tier": tier,
                "credit_limit": limit,
                "balance": oracles.money(limit * Decimal(f"{used:.4f}")),
                "payment_terms_days": rng.choice((30, 45, 60)),
            }
        )

    addr_id = 0
    addresses: dict[str, list[int]] = defaultdict(list)
    for c in t["customers"]:
        n = 1 + (rng.random() < 0.35) + (rng.random() < 0.1)
        for label in ADDRESS_LABELS[:n]:
            addr_id += 1
            city = rng.choice(cities)
            t["delivery_addresses"].append(
                {
                    "id": addr_id,
                    "customer_id": c["id"],
                    "label": label,
                    "city": city,
                    "warehouse_code": city_wh[city],
                }
            )
            addresses[c["id"]].append(addr_id)

    # Price contracts for ~40 % of customers: current, expired and minimum-quantity terms.
    active = [p for p in products if p["status"] == "active"]
    factors: dict[str, dict[str, int]] = defaultdict(dict)
    for u in t["uom_conversions"]:
        factors[u["sku"]][u["uom"]] = u["factor"]
    contracts: dict[tuple[str, str], list[oracles.PriceContract]] = defaultdict(list)
    favourites: dict[str, list[Row]] = {}
    contract_id = 0
    with_contract = {c["id"] for c in rng.sample(t["customers"], round(0.4 * scale.customers))}
    for c in t["customers"]:
        picks: list[Row] = []
        if c["id"] in with_contract:
            picks = rng.sample(active, rng.randint(3, 12))
            for p in picks:
                contract_id += 1
                kind = rng.random()
                if kind < 0.75:
                    start = AS_OF - timedelta(days=rng.randint(200, 700))
                    end = AS_OF + timedelta(days=rng.randint(30, 365))
                else:
                    end = AS_OF - timedelta(days=rng.randint(1, 200))
                    start = end - timedelta(days=rng.randint(90, 365))
                min_qty = (
                    factors[p["sku"]]["BOX"] * rng.randint(5, 20) if rng.random() < 0.25 else 0
                )
                price = _price(float(p["list_price"]) * rng.uniform(0.78, 0.95))
                row = {
                    "id": contract_id,
                    "customer_id": c["id"],
                    "sku": p["sku"],
                    "unit_price": price,
                    "valid_from": start,
                    "valid_to": end,
                    "min_qty_base": min_qty,
                }
                t["price_contracts"].append(row)
                contracts[(c["id"], p["sku"])].append(
                    oracles.PriceContract(p["sku"], price, start, end, min_qty)
                )
        favourites[c["id"]] = picks + rng.sample(products, 15)

    # Order history over 24 months, priced by the oracles.
    product_by_sku = {p["sku"]: p for p in products}
    drafts = []
    for _ in range(scale.orders):
        c = rng.choice(t["customers"])
        drafts.append((AS_OF - timedelta(days=rng.randint(0, HISTORY_DAYS - 1)), c))
    drafts.sort(key=lambda d: (d[0], d[1]["id"]))
    for n, (day, c) in enumerate(drafts, start=1):
        order_id = f"SO{n:06d}"
        pool = favourites[c["id"]] if rng.random() < 0.8 else products
        chosen = rng.sample(pool, min(rng.randint(1, 7), len(pool)))
        subtotal = Decimal("0")
        for line_no, p in enumerate(chosen, start=1):
            uoms = sorted(factors[p["sku"]])
            uom = rng.choices(uoms, weights=[{"BOX": 6, "CTN": 2, "EA": 1}[u] for u in uoms])[0]
            qty = rng.randint(1, {"BOX": 20, "CTN": 5, "EA": 50}[uom])
            qty_base = oracles.to_base_qty(qty, uom, factors[p["sku"]])
            price = oracles.unit_price(
                product_by_sku[p["sku"]]["list_price"],
                contracts[(c["id"], p["sku"])],
                day,
                qty_base,
                sku=p["sku"],
            )
            total = oracles.line_total(price, qty_base)
            subtotal += total
            t["order_lines"].append(
                {
                    "order_id": order_id,
                    "line_no": line_no,
                    "sku": p["sku"],
                    "qty": qty,
                    "uom": uom,
                    "qty_base": qty_base,
                    "unit_price": price,
                    "line_total": total,
                }
            )
        vat = oracles.vat(subtotal)
        t["orders"].append(
            {
                "id": order_id,
                "customer_id": c["id"],
                "order_date": day,
                "status": "delivered",
                "delivery_address_id": rng.choice(addresses[c["id"]]),
                "subtotal": subtotal,
                "vat": vat,
                "total": subtotal + vat,
                "idempotency_key": None,
            }
        )

    return Dataset(seed=seed, scale=scale, as_of=AS_OF, tables=t)


def _json_default(value: object) -> str:
    if isinstance(value, Decimal | date):
        return str(value)
    raise TypeError(type(value))


def dataset_hash(ds: Dataset) -> str:
    """SHA-256 of the dataset's canonical JSON form."""
    blob = json.dumps(ds.tables, sort_keys=True, default=_json_default, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()
