"""Smoke tests for Scenarios A–H. These exercise the data + graph layer
*without* hitting the LLM (no OpenAI key required to run).

Pre-req: run scripts/init_schema.py + scripts/seed_data.py + scripts/build_graph.py first.
"""
from __future__ import annotations

import os

import pytest

from src.db.federation import get_registry
from src.db.queries import (
    check_inventory,
    find_car,
    get_service_history,
    top_technician_for_specialization,
)
from src.graph.queries import (
    common_issues_for_model,
    estimate_cost,
    find_common_parts,
    recommend_services_for_new_car,
)


@pytest.fixture(scope="module", autouse=True)
def _require_seeded():
    reg = get_registry()
    for bid, info in reg.branches.items():
        if not info.absolute_db_path().exists():
            pytest.skip(f"Branch DB missing — run scripts/init_schema.py + scripts/seed_data.py first ({bid})")
    if not (os.path.exists("data/graph.gpickle")):
        pytest.skip("Knowledge graph not built — run scripts/build_graph.py first")


def test_scenario_a_returning_car():
    """Scenario A: pull up service history for an existing car."""
    reg = get_registry()
    # Find any car that actually has history
    for bid in reg.all_branch_ids():
        with reg.session(bid) as s:
            from src.db.models import Car

            cars = s.execute(Car.__table__.select()).all()
            if not cars:
                continue
            car = cars[0]
            history = get_service_history(car.vin)
            assert isinstance(history, list)
            return
    pytest.fail("No cars found in any branch")


def test_scenario_c_first_time_car_recommendations():
    """Scenario C: a never-seen car should still get graph-based recommendations."""
    rec = recommend_services_for_new_car(
        brand="Hyundai", model="Creta", year=2022, fuel="Diesel", km=45000
    )
    assert isinstance(rec, list)
    assert len(rec) > 0, "Expected at least one recommended service"
    assert "service_type" in rec[0]
    assert "avg_cost" in rec[0]


def test_scenario_d_spare_part_lookup():
    parts = find_common_parts("Swift", service_type=None)
    assert isinstance(parts, list)


def test_scenario_e_recurring_issue():
    issues = common_issues_for_model("Nexon")
    assert isinstance(issues, list)


def test_scenario_g_cost_estimate():
    est = estimate_cost("City", "Oil Change")
    if est is not None:
        assert est["mean"] >= 0
        assert est["p25"] <= est["p75"]


def test_scenario_h_inventory():
    reg = get_registry()
    bid = next(iter(reg.all_branch_ids()))
    rows = check_inventory(bid, "oil filter")
    assert isinstance(rows, list)


def test_scenario_f_top_technician():
    reg = get_registry()
    bid = next(iter(reg.all_branch_ids()))
    t = top_technician_for_specialization(bid, "AC")
    # may be None on small samples; just assert the call works
    assert t is None or "technician_id" in t


def test_scenario_b_cross_branch_visit():
    """Find a VIN that has service records in more than one branch."""
    reg = get_registry()
    from src.db.models import ServiceRecord

    seen_vins: dict[str, set[str]] = {}
    for bid in reg.all_branch_ids():
        with reg.session(bid) as s:
            for sr in s.execute(ServiceRecord.__table__.select()).all():
                vin = sr.vin
                seen_vins.setdefault(vin, set()).add(bid)

    multi = {v: bs for v, bs in seen_vins.items() if len(bs) > 1}
    assert multi, "Expected ≥1 car with cross-branch history (Scenario B)"
