from typing import Any

import pytest

from oi.eval.cases import Case
from oi.eval.suites.phase00 import grade


def c(kind: str, inp: dict[str, Any], expected: Any) -> Case:
    return Case(id="t", phase=0, kind=kind, input=inp, expected={"value": expected})


GOOD = [
    c("uom", {"qty": 3, "uom": "CTN", "factors": {"EA": 1, "BOX": 100, "CTN": 1000}}, 3000),
    c("uom", {"qty": 1, "uom": "PALLET", "factors": {"EA": 1}}, "error:UnknownUom"),
    c(
        "price",
        {
            "list_price": "0.12",
            "on": "2026-06-01",
            "qty_base": 100,
            "contracts": [
                {
                    "unit_price": "0.10",
                    "valid_from": "2026-01-01",
                    "valid_to": "2026-12-31",
                    "min_qty_base": 0,
                }
            ],
        },
        "0.10",
    ),
    c("line_total", {"unit_price": "0.1234", "qty_base": 1000}, "123.40"),
    c("vat", {"amount": "123.45"}, "6.17"),
    c("shortfall", {"qty_base": 150, "stock": {"DXB": 100, "AUH": 30}, "warehouse": None}, 20),
    c("credit", {"balance": "9000", "limit": "10000", "order_total": "1000.01"}, False),
    c("permission", {"role": "customer_user", "customer_ids": ["C1"], "customer_id": "C2"}, False),
]


@pytest.mark.parametrize("case", GOOD, ids=lambda x: x.kind)
def test_correct_expectation_passes(case: Case) -> None:
    result = grade(case)
    assert result.passed, result
    assert result.checks == {"value": True}


def test_wrong_expectation_fails() -> None:
    result = grade(c("vat", {"amount": "100.00"}, "5.01"))
    assert not result.passed
    assert result.trace[-1] == {"expected": "5.01", "actual": "5.00"}


def test_dataset_hash_case() -> None:
    from oi.data.generator import SCALES, dataset_hash, generate

    h = dataset_hash(generate(3, SCALES["small"]))
    assert grade(c("dataset_hash", {"seed": 3, "scale": "small"}, h)).passed


def test_unknown_kind_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown case kind 'nope'"):
        grade(c("nope", {}, 1))
