"""Read-side helpers over the persisted knowledge graph."""
from __future__ import annotations

import os
import pickle
import statistics
from pathlib import Path
from typing import Any

import networkx as nx

from src.graph import schema as S

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GRAPH_PATH = PROJECT_ROOT / "data" / "graph.gpickle"


_graph_cache: nx.MultiDiGraph | None = None


def load_graph(path: str | None = None) -> nx.MultiDiGraph:
    global _graph_cache
    if _graph_cache is not None:
        return _graph_cache
    p = Path(path or os.getenv("GRAPH_PATH", str(DEFAULT_GRAPH_PATH)))
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    with open(p, "rb") as f:
        _graph_cache = pickle.load(f)
    return _graph_cache


def reset_graph_cache() -> None:
    global _graph_cache
    _graph_cache = None


# --------------------------------------------------------- Recommendations

def _km_bucket(km: int) -> str:
    if km < 15000:
        return "10k"
    if km < 30000:
        return "20k"
    if km < 50000:
        return "40k"
    if km < 75000:
        return "60k"
    if km < 100000:
        return "80k"
    return "100k+"


def recommend_services_for_new_car(
    brand: str, model: str, year: int | None, fuel: str | None, km: int
) -> list[dict[str, Any]]:
    """Rank services historically performed on cars of the same model & similar km."""
    g = load_graph()
    aggs = g.graph.get("aggregates", {})
    services_per_model = aggs.get("services_per_model", {})
    cost_per_ms = aggs.get("cost_per_model_service", {})
    parts_per_ms = aggs.get("parts_per_model_service", {})

    bucket = _km_bucket(km)
    candidate_models = [model]
    # Add similar models as a fallback if direct history is sparse
    mid = S.model_id(model)
    if mid in g:
        for _, neighbor, k, data in g.out_edges(mid, keys=True, data=True):
            if data.get("type") == S.E_SIMILAR_TO:
                neigh_name = g.nodes[neighbor].get("name")
                if neigh_name and neigh_name not in candidate_models:
                    candidate_models.append(neigh_name)

    aggregate: dict[str, dict[str, Any]] = {}
    for m in candidate_models:
        per = services_per_model.get(m, {})
        for stype, count in per.items():
            entry = aggregate.setdefault(
                stype, {"service_type": stype, "count": 0, "costs": [], "top_parts": {}}
            )
            entry["count"] += count
            entry["costs"].extend(cost_per_ms.get(f"{m}|{stype}", []))
            for pid, q in parts_per_ms.get(f"{m}|{stype}", {}).items():
                entry["top_parts"][pid] = entry["top_parts"].get(pid, 0) + q

    ranked: list[dict[str, Any]] = []
    for stype, entry in aggregate.items():
        costs = entry["costs"] or [0.0]
        # Top 3 parts with names
        top_parts = sorted(entry["top_parts"].items(), key=lambda x: -x[1])[:3]
        named_parts = []
        for pid, q in top_parts:
            node = g.nodes.get(S.part_id(pid))
            if not node:
                continue
            named_parts.append(
                {
                    "part_name": node.get("part_name"),
                    "part_brand": node.get("part_brand"),
                    "is_oem": node.get("is_oem"),
                    "usage_count": q,
                }
            )
        ranked.append(
            {
                "service_type": stype,
                "frequency": entry["count"],
                "avg_cost": round(statistics.mean(costs), 2),
                "p25_cost": round(_percentile(costs, 25), 2),
                "p75_cost": round(_percentile(costs, 75), 2),
                "top_parts": named_parts,
                "km_bucket": bucket,
            }
        )
    ranked.sort(key=lambda x: -x["frequency"])
    return ranked[:8]


def common_issues_for_model(model: str) -> list[dict[str, Any]]:
    g = load_graph()
    mid = S.model_id(model)
    if mid not in g:
        return []
    out: list[dict[str, Any]] = []
    for u, _, _, data in g.in_edges(mid, keys=True, data=True):
        if data.get("type") != S.E_COMMON_FOR:
            continue
        node = g.nodes[u]
        out.append(
            {
                "issue_category": node.get("issue_category"),
                "description": node.get("description"),
                "frequency": data.get("frequency", 0),
            }
        )
    out.sort(key=lambda x: -x["frequency"])
    return out


def parts_used_for_service(model: str, service_type: str) -> list[dict[str, Any]]:
    g = load_graph()
    aggs = g.graph.get("aggregates", {})
    parts_per_ms = aggs.get("parts_per_model_service", {})
    bag = parts_per_ms.get(f"{model}|{service_type}", {})
    rows: list[dict[str, Any]] = []
    for pid, q in sorted(bag.items(), key=lambda x: -x[1]):
        node = g.nodes.get(S.part_id(pid))
        if not node:
            continue
        rows.append(
            {
                "part_id": pid,
                "part_name": node.get("part_name"),
                "part_brand": node.get("part_brand"),
                "is_oem": node.get("is_oem"),
                "unit_price": node.get("unit_price"),
                "usage_count": q,
            }
        )
    return rows[:15]


def estimate_cost(model: str, service_type: str) -> dict[str, Any] | None:
    g = load_graph()
    aggs = g.graph.get("aggregates", {})
    costs = aggs.get("cost_per_model_service", {}).get(f"{model}|{service_type}", [])
    if not costs:
        return None
    return {
        "model": model,
        "service_type": service_type,
        "n": len(costs),
        "mean": round(statistics.mean(costs), 2),
        "p25": round(_percentile(costs, 25), 2),
        "p50": round(_percentile(costs, 50), 2),
        "p75": round(_percentile(costs, 75), 2),
    }


def find_common_parts(model: str, service_type: str | None = None) -> list[dict[str, Any]]:
    if service_type:
        return parts_used_for_service(model, service_type)
    g = load_graph()
    aggs = g.graph.get("aggregates", {})
    bag = aggs.get("parts_used_per_model", {}).get(model, {})
    rows: list[dict[str, Any]] = []
    for pid, q in sorted(bag.items(), key=lambda x: -x[1]):
        node = g.nodes.get(S.part_id(pid))
        if not node:
            continue
        rows.append(
            {
                "part_id": pid,
                "part_name": node.get("part_name"),
                "part_brand": node.get("part_brand"),
                "is_oem": node.get("is_oem"),
                "unit_price": node.get("unit_price"),
                "usage_count": q,
            }
        )
    return rows[:15]


# --------------------------------------------------------- Util

def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)
