"""LangChain tools the LLM agent can call.

Each tool wraps a function from src.db.queries or src.graph.queries.
"""
from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from src.db import queries as dbq
from src.graph import queries as gq


def _json(obj: Any) -> str:
    """Compact JSON for tool returns — agents handle JSON well."""
    return json.dumps(obj, ensure_ascii=False, default=str)


@tool
def lookup_car_by_reg(reg_or_vin: str) -> str:
    """Look up a car by registration number OR VIN across every branch.

    Returns JSON with car details + the branch_id that owns the record, or
    {"found": false} when nothing matches.
    """
    car = dbq.find_car(reg_or_vin)
    if car is None:
        return _json({"found": False, "query": reg_or_vin})
    return _json({"found": True, **car})


@tool
def get_service_history(vin: str) -> str:
    """Return chronological service history for a VIN across all branches as JSON list."""
    history = dbq.get_service_history(vin)
    return _json({"vin": vin, "n_records": len(history), "records": history})


@tool
def recommend_services_for_new_car(
    brand: str, model: str, year: int, fuel: str, km: int
) -> str:
    """Recommend services for a first-time car using graph-based similarity to historical cars of the same model + km bucket.

    Returns ranked list of {service_type, frequency, avg_cost, p25_cost, p75_cost, top_parts}.
    """
    rec = gq.recommend_services_for_new_car(brand, model, year, fuel, km)
    return _json(
        {"brand": brand, "model": model, "year": year, "fuel": fuel, "km": km, "recommendations": rec}
    )


@tool
def find_common_parts(model: str, service_type: str | None = None) -> str:
    """Top-N parts used for a given model (optionally filtered to a service_type).

    Returns ranked list with {part_name, part_brand, is_oem, unit_price, usage_count}.
    """
    parts = gq.find_common_parts(model, service_type)
    return _json({"model": model, "service_type": service_type, "parts": parts})


@tool
def find_recurring_issues(model: str) -> str:
    """Issues that recur frequently for a given model across all branches.

    Returns list of {issue_category, description, frequency}.
    """
    issues = gq.common_issues_for_model(model)
    return _json({"model": model, "issues": issues})


@tool
def check_inventory(branch_id: str, part_name: str) -> str:
    """Stock at a specific branch for parts whose name matches `part_name` (substring match)."""
    items = dbq.check_inventory(branch_id, part_name)
    return _json({"branch_id": branch_id, "part_name": part_name, "items": items})


@tool
def estimate_cost(model: str, service_type: str) -> str:
    """Estimate cost for `service_type` on `model` from historical data — returns mean, p25, p50, p75 and sample size."""
    est = gq.estimate_cost(model, service_type)
    if est is None:
        return _json({"model": model, "service_type": service_type, "found": False})
    return _json({"found": True, **est})


@tool
def get_top_technician(branch_id: str, specialization: str) -> str:
    """Pick the technician at `branch_id` with the strongest history for `specialization` (e.g., "DSG", "AC", "Diesel")."""
    t = dbq.top_technician_for_specialization(branch_id, specialization)
    if t is None:
        return _json({"branch_id": branch_id, "found": False})
    return _json({"branch_id": branch_id, "found": True, **t})


ALL_TOOLS = [
    lookup_car_by_reg,
    get_service_history,
    recommend_services_for_new_car,
    find_common_parts,
    find_recurring_issues,
    check_inventory,
    estimate_cost,
    get_top_technician,
]
