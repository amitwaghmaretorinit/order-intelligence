import os

import pytest
from sqlalchemy import Engine

from oi.cli import main
from oi.data.generator import SCALES, dataset_hash, generate


def test_seed_command_loads_and_prints_hash(
    db_engine: Engine, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", db_engine.url.render_as_string(hide_password=False))
    assert main(["seed", "--seed", "42", "--scale", "small"]) == 0
    out = capsys.readouterr().out
    assert dataset_hash(generate(42, SCALES["small"])) in out
    assert "orders" in out
    assert os.environ["DATABASE_URL"].endswith("oi_test")
