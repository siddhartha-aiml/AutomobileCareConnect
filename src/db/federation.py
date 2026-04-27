"""Federated SQL router — one SQLAlchemy engine per branch SQLite file.

Each branch DB has identical schema (per README §16 assumption #4). Cross-branch
queries fan out and stitch results.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class BranchInfo:
    id: str
    name: str
    city: str
    state: str
    db_path: str

    def absolute_db_path(self) -> Path:
        p = Path(self.db_path)
        return p if p.is_absolute() else PROJECT_ROOT / p


class FederatedRegistry:
    """Holds engines and sessionmakers for every branch + the reference DB."""

    def __init__(self, config_path: str | None = None) -> None:
        config_path = config_path or os.getenv(
            "BRANCHES_CONFIG", str(PROJECT_ROOT / "config" / "branches.yaml")
        )
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        self.branches: dict[str, BranchInfo] = {}
        self._engines: dict[str, Engine] = {}
        self._sessions: dict[str, sessionmaker] = {}

        for entry in cfg["branches"]:
            info = BranchInfo(**entry)
            self.branches[info.id] = info
            engine = create_engine(
                f"sqlite:///{info.absolute_db_path()}", future=True
            )
            self._engines[info.id] = engine
            self._sessions[info.id] = sessionmaker(bind=engine, future=True)

        ref_path = Path(cfg["reference_db"])
        if not ref_path.is_absolute():
            ref_path = PROJECT_ROOT / ref_path
        self.reference_db_path = ref_path
        self.reference_engine = create_engine(
            f"sqlite:///{ref_path}", future=True
        )
        self.reference_session = sessionmaker(bind=self.reference_engine, future=True)

    # ------------------------------------------------------------------
    def all_branch_ids(self) -> Iterable[str]:
        return self.branches.keys()

    def engine(self, branch_id: str) -> Engine:
        return self._engines[branch_id]

    def session(self, branch_id: str) -> Session:
        return self._sessions[branch_id]()


_registry: FederatedRegistry | None = None


def get_registry() -> FederatedRegistry:
    global _registry
    if _registry is None:
        _registry = FederatedRegistry()
    return _registry


def reset_registry() -> None:
    """Force re-load (useful in tests)."""
    global _registry
    _registry = None
