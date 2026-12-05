"""`oi seed`: migrate the database and load a generated dataset."""

from __future__ import annotations

import argparse

from oi.data.generator import SCALES


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("seed", help="migrate the database and load synthetic data")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--scale", choices=sorted(SCALES), default="small")
    p.set_defaults(handler=_seed)


def _seed(args: argparse.Namespace) -> int:
    from oi.data.generator import dataset_hash, generate
    from oi.data.loader import load
    from oi.db.session import make_engine, upgrade_db

    upgrade_db()
    ds = generate(args.seed, SCALES[args.scale])
    engine = make_engine()
    try:
        load(ds, engine)
    finally:
        engine.dispose()
    for name, rows in ds.tables.items():
        print(f"{name:>18}  {len(rows):>7,}")
    print(f"seed={args.seed} scale={args.scale} as_of={ds.as_of} hash={dataset_hash(ds)}")
    return 0
