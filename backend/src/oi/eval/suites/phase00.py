"""Phase 0 suite: grade the deterministic oracles and dataset determinism against
hand-computed expectations. Every later phase is graded with these oracles."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

from oi.domain import oracles
from oi.eval.cases import Case
from oi.eval.runner import CaseResult, PhaseSuite, RunSummary


def _uom(i: dict[str, Any]) -> Any:
    return oracles.to_base_qty(i["qty"], i["uom"], i["factors"])


def _price(i: dict[str, Any]) -> Any:
    # A case prices one product; contracts without a "sku" belong to it.
    sku = i.get("sku", "CASE-SKU")
    contracts = [
        oracles.PriceContract(
            c.get("sku", sku),
            Decimal(c["unit_price"]),
            date.fromisoformat(c["valid_from"]),
            date.fromisoformat(c["valid_to"]),
            c.get("min_qty_base", 0),
        )
        for c in i.get("contracts", [])
    ]
    return oracles.unit_price(
        Decimal(i["list_price"]), contracts, date.fromisoformat(i["on"]), i["qty_base"], sku=sku
    )


def _line_total(i: dict[str, Any]) -> Any:
    return oracles.line_total(Decimal(i["unit_price"]), i["qty_base"])


def _vat(i: dict[str, Any]) -> Any:
    return oracles.vat(Decimal(i["amount"]))


def _shortfall(i: dict[str, Any]) -> Any:
    return oracles.shortfall(i["qty_base"], i["stock"], i.get("warehouse"))


def _credit(i: dict[str, Any]) -> Any:
    return oracles.credit_ok(Decimal(i["balance"]), Decimal(i["limit"]), Decimal(i["order_total"]))


def _permission(i: dict[str, Any]) -> Any:
    actor = oracles.Actor(i["role"], frozenset(i["customer_ids"]))
    return oracles.can_act_for(actor, i["customer_id"])


def _dataset_hash(i: dict[str, Any]) -> Any:
    from oi.data.generator import SCALES, dataset_hash, generate

    return dataset_hash(generate(i["seed"], SCALES[i["scale"]]))


KINDS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "uom": _uom,
    "price": _price,
    "line_total": _line_total,
    "vat": _vat,
    "shortfall": _shortfall,
    "credit": _credit,
    "permission": _permission,
    "dataset_hash": _dataset_hash,
}


def grade(case: Case) -> CaseResult:
    fn = KINDS.get(case.kind)
    if fn is None:
        raise ValueError(f"unknown case kind {case.kind!r}")
    expected = case.expected["value"]
    try:
        actual: Any = fn(case.input)
    except ValueError as exc:  # includes UnknownUom
        actual = f"error:{type(exc).__name__}"
    if isinstance(actual, Decimal) and isinstance(expected, str):
        ok = not expected.startswith("error:") and Decimal(expected) == actual
        actual = str(actual)
    else:
        ok = actual == expected
    return CaseResult(
        case_id=case.id,
        passed=ok,
        checks={"value": ok},
        trace=[{"input": case.input}, {"expected": expected, "actual": actual}],
    )


MIN_CASES = 20

SUITE = PhaseSuite(
    grader=grade,
    gate=f"every case passes, at least {MIN_CASES} cases",
    gate_passed=lambda s: s.total >= MIN_CASES and s.passed == s.total,
)

__all__ = ["SUITE", "RunSummary", "grade"]
