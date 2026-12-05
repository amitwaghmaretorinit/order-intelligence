from datetime import date
from decimal import Decimal

import pytest

from oi.domain.oracles import (
    Actor,
    PriceContract,
    UnknownUom,
    available,
    can_act_for,
    credit_ok,
    line_total,
    money,
    shortfall,
    to_base_qty,
    unit_price,
    vat,
)

FACTORS = {"EA": 1, "BOX": 100, "CTN": 1000}
D = Decimal


# --- UOM -------------------------------------------------------------------


def test_converts_cartons_to_base_units() -> None:
    assert to_base_qty(3, "CTN", FACTORS) == 3000


def test_uom_lookup_is_case_insensitive() -> None:
    assert to_base_qty(2, "box", FACTORS) == 200


def test_unknown_uom_is_rejected() -> None:
    with pytest.raises(UnknownUom):
        to_base_qty(1, "PALLET", FACTORS)


@pytest.mark.parametrize("qty", [0, -5])
def test_non_positive_quantity_is_rejected(qty: int) -> None:
    with pytest.raises(ValueError):
        to_base_qty(qty, "EA", FACTORS)


# --- Pricing ----------------------------------------------------------------

LIST = D("0.12")
TODAY = date(2026, 12, 5)


def contract(
    price: str, *, frm: date = date(2026, 1, 1), to: date = date(2026, 12, 31), min_qty: int = 0
) -> PriceContract:
    return PriceContract("GLV-1", D(price), frm, to, min_qty)


def test_list_price_applies_without_contract() -> None:
    assert unit_price(LIST, [], TODAY, 100, sku="GLV-1") == LIST


def test_valid_contract_overrides_list_price() -> None:
    assert unit_price(LIST, [contract("0.10")], TODAY, 100, sku="GLV-1") == D("0.10")


def test_expired_contract_is_ignored() -> None:
    expired = contract("0.08", frm=date(2025, 1, 1), to=date(2025, 12, 31))
    assert unit_price(LIST, [expired], TODAY, 100, sku="GLV-1") == LIST


def test_contract_below_minimum_quantity_is_ignored() -> None:
    assert unit_price(LIST, [contract("0.09", min_qty=1000)], TODAY, 999, sku="GLV-1") == LIST


def test_lowest_applicable_contract_wins() -> None:
    contracts = [contract("0.10"), contract("0.09", min_qty=500)]
    assert unit_price(LIST, contracts, TODAY, 500, sku="GLV-1") == D("0.09")


def test_contract_validity_is_inclusive_of_end_date() -> None:
    assert unit_price(LIST, [contract("0.10")], date(2026, 12, 31), 1, sku="GLV-1") == D("0.10")


def test_contract_never_raises_price_above_list() -> None:
    assert unit_price(LIST, [contract("0.50")], TODAY, 1, sku="GLV-1") == LIST


# --- Money ------------------------------------------------------------------


def test_money_rounds_half_up() -> None:
    assert money(D("1.005")) == D("1.01")
    assert money(D("1.004")) == D("1.00")


def test_line_total_multiplies_and_rounds() -> None:
    assert line_total(D("0.1234"), 1000) == D("123.40")


def test_vat_is_five_percent_rounded() -> None:
    assert vat(D("123.45")) == D("6.17")


# --- Stock ------------------------------------------------------------------


def test_available_subtracts_reserved() -> None:
    assert available(100, 30) == 70


def test_available_is_never_negative() -> None:
    assert available(10, 30) == 0


def test_shortfall_across_all_warehouses() -> None:
    assert shortfall(150, {"DXB": 100, "AUH": 30}, None) == 20


def test_shortfall_in_one_warehouse() -> None:
    assert shortfall(150, {"DXB": 100, "AUH": 300}, "DXB") == 50


def test_no_shortfall_when_enough_stock() -> None:
    assert shortfall(100, {"DXB": 100}, "DXB") == 0


def test_unknown_warehouse_has_no_stock() -> None:
    assert shortfall(5, {"DXB": 100}, "SHJ") == 5


# --- Credit -----------------------------------------------------------------


def test_order_within_credit_limit_is_ok() -> None:
    assert credit_ok(D("9000"), D("10000"), D("1000")) is True


def test_order_over_credit_limit_is_refused() -> None:
    assert credit_ok(D("9000"), D("10000"), D("1000.01")) is False


# --- Permissions ------------------------------------------------------------


def test_customer_user_may_act_for_own_customer() -> None:
    assert can_act_for(Actor("customer_user", frozenset({"C001"})), "C001")


def test_customer_user_may_not_act_for_other_tenant() -> None:
    assert not can_act_for(Actor("customer_user", frozenset({"C001"})), "C002")


def test_sales_rep_limited_to_assigned_customers() -> None:
    rep = Actor("sales_rep", frozenset({"C001", "C003"}))
    assert can_act_for(rep, "C003")
    assert not can_act_for(rep, "C002")


def test_admin_may_act_for_any_customer() -> None:
    assert can_act_for(Actor("admin", frozenset()), "C999")


def test_contract_for_another_sku_is_ignored() -> None:
    other = PriceContract("TIS-9", D("0.01"), date(2026, 1, 1), date(2026, 12, 31), 0)
    assert unit_price(LIST, [other], TODAY, 100, sku="GLV-1") == LIST


def test_contract_for_same_sku_applies() -> None:
    assert unit_price(LIST, [contract("0.10")], TODAY, 100, sku="GLV-1") == D("0.10")
