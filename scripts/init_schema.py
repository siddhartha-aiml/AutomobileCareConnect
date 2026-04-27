"""Create the per-branch SQLite schema in every branch DB + the reference catalog DB."""
from __future__ import annotations

import sys
from pathlib import Path

# Make sure project root is importable when running as `python scripts/init_schema.py`
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.db.federation import get_registry  # noqa: E402
from src.db.models import Base  # noqa: E402


def main() -> None:
    reg = get_registry()

    # Per-branch DBs
    for bid, info in reg.branches.items():
        path = info.absolute_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        # Drop any prior schema to keep dev cycles idempotent
        Base.metadata.drop_all(reg.engine(bid))
        Base.metadata.create_all(reg.engine(bid))
        print(f"  ✓ {bid:12s} -> {path}")

    # Reference catalog (same schema; only parts_catalog will be populated there)
    reg.reference_db_path.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.drop_all(reg.reference_engine)
    Base.metadata.create_all(reg.reference_engine)
    print(f"  ✓ reference   -> {reg.reference_db_path}")

    print("Schema initialized.")


if __name__ == "__main__":
    main()
