"""ETL: SQLite (per branch) -> NetworkX MultiDiGraph.

Builds the schema described in README §4 and computes the derived edges
SIMILAR_TO and COMMON_FOR (§10).
"""
from __future__ import annotations

from collections import Counter, defaultdict

import networkx as nx
from sqlalchemy import select

from src.db.federation import get_registry
from src.db.models import (
    Car,
    Customer,
    IssueReported,
    PartUsage,
    PartsCatalog,
    ServiceRecord,
    Technician,
)
from src.graph import schema as S


def build_graph() -> nx.MultiDiGraph:
    reg = get_registry()
    g: nx.MultiDiGraph = nx.MultiDiGraph()

    # Branch nodes are static (from config)
    for bid, info in reg.branches.items():
        g.add_node(
            S.branch_id(bid),
            type=S.N_BRANCH,
            id=bid,
            name=info.name,
            city=info.city,
            state=info.state,
        )

    # Track per-model aggregate stats for derived edges
    parts_used_per_model: dict[str, Counter] = defaultdict(Counter)
    issues_per_model: dict[str, Counter] = defaultdict(Counter)
    services_per_model: dict[str, Counter] = defaultdict(Counter)
    cost_per_model_service: dict[tuple[str, str], list[float]] = defaultdict(list)
    parts_per_model_service: dict[tuple[str, str], Counter] = defaultdict(Counter)

    # Walk every branch DB
    for bid in reg.all_branch_ids():
        with reg.session(bid) as s:
            # ---- Parts catalog (mirrored across branches; add once)
            for p in s.execute(select(PartsCatalog)).scalars():
                pid = S.part_id(p.part_id)
                if pid not in g:
                    g.add_node(
                        pid,
                        type=S.N_PART,
                        part_id=p.part_id,
                        part_name=p.part_name,
                        part_brand=p.part_brand,
                        is_oem=bool(p.is_oem),
                        unit_price=float(p.unit_price or 0.0),
                    )
                    for m in (p.compatible_models or "").split(","):
                        m = m.strip()
                        if not m:
                            continue
                        mid = S.model_id(m)
                        if mid not in g:
                            g.add_node(mid, type=S.N_MODEL, name=m)
                        g.add_edge(pid, mid, key=S.E_COMPATIBLE_WITH, type=S.E_COMPATIBLE_WITH)

            # ---- Customers
            for c in s.execute(select(Customer)).scalars():
                cid = S.customer_id(c.customer_id)
                g.add_node(
                    cid,
                    type=S.N_CUSTOMER,
                    customer_id=c.customer_id,
                    name=c.name,
                    city=c.city,
                )

            # ---- Technicians (scoped per branch)
            for t in s.execute(select(Technician)).scalars():
                tid = S.technician_id(t.technician_id)
                g.add_node(
                    tid,
                    type=S.N_TECHNICIAN,
                    technician_id=t.technician_id,
                    name=t.name,
                    specialization=t.specialization,
                    years_exp=t.years_exp,
                    branch_id=bid,
                )
                g.add_edge(tid, S.branch_id(bid), key=S.E_AT_BRANCH, type=S.E_AT_BRANCH)

            # ---- Cars + Brand + Model
            for car in s.execute(select(Car)).scalars():
                cid = S.car_id(car.vin)
                if cid not in g:
                    g.add_node(
                        cid,
                        type=S.N_CAR,
                        vin=car.vin,
                        registration_no=car.registration_no,
                        brand=car.brand,
                        model=car.model,
                        variant=car.variant,
                        year=car.year,
                        fuel_type=car.fuel_type,
                        transmission=car.transmission,
                        home_branch=bid,
                    )
                bid_brand = S.brand_id(car.brand)
                bid_model = S.model_id(car.model)
                if bid_brand not in g:
                    g.add_node(bid_brand, type=S.N_BRAND, name=car.brand)
                if bid_model not in g:
                    g.add_node(bid_model, type=S.N_MODEL, name=car.model)
                g.add_edge(bid_model, bid_brand, key=S.E_OF_BRAND, type=S.E_OF_BRAND)
                g.add_edge(cid, bid_model, key=S.E_OF_MODEL, type=S.E_OF_MODEL)
                if car.customer_id:
                    g.add_edge(
                        cid,
                        S.customer_id(car.customer_id),
                        key=S.E_OWNED_BY,
                        type=S.E_OWNED_BY,
                    )

            # ---- Service records + part usages + issues
            for sr in s.execute(select(ServiceRecord)).scalars():
                sid = S.service_id(sr.service_id)
                g.add_node(
                    sid,
                    type=S.N_SERVICE,
                    service_id=sr.service_id,
                    service_date=sr.service_date.isoformat() if sr.service_date else None,
                    odometer_km=sr.odometer_km,
                    service_type=sr.service_type,
                    notes=sr.notes,
                    total_cost=float(sr.total_cost or 0.0),
                    branch_id=bid,
                )
                car_node = S.car_id(sr.vin) if sr.vin else None
                if car_node and car_node in g:
                    g.add_edge(sid, car_node, key=S.E_PERFORMED_ON, type=S.E_PERFORMED_ON)
                    g.add_edge(
                        car_node,
                        S.branch_id(bid),
                        key=f"SERVICED_AT::{sr.service_id}",
                        type=S.E_SERVICED_AT,
                        date=sr.service_date.isoformat() if sr.service_date else None,
                        km=sr.odometer_km,
                    )
                    car_attrs = g.nodes[car_node]
                    services_per_model[car_attrs["model"]][sr.service_type or ""] += 1
                    cost_per_model_service[
                        (car_attrs["model"], sr.service_type or "")
                    ].append(float(sr.total_cost or 0.0))

                g.add_edge(sid, S.branch_id(bid), key=S.E_AT_BRANCH, type=S.E_AT_BRANCH)
                if sr.technician_id:
                    g.add_edge(
                        sid,
                        S.technician_id(sr.technician_id),
                        key=S.E_BY_TECHNICIAN,
                        type=S.E_BY_TECHNICIAN,
                    )

                # Service-type node
                stype_id = S.service_type_id(sr.service_type or "Unknown")
                if stype_id not in g:
                    g.add_node(stype_id, type=S.N_SERVICE_TYPE, name=sr.service_type or "Unknown")
                g.add_edge(sid, stype_id, key=S.E_INCLUDED_SERVICE, type=S.E_INCLUDED_SERVICE)

                # Parts used in this service
                pus = (
                    s.execute(
                        select(PartUsage, PartsCatalog).join(
                            PartsCatalog, PartsCatalog.part_id == PartUsage.part_id
                        )
                        .where(PartUsage.service_id == sr.service_id)
                    )
                    .all()
                )
                for pu, pcat in pus:
                    g.add_edge(
                        sid,
                        S.part_id(pu.part_id),
                        key=f"USED_PART::{pu.usage_id}",
                        type=S.E_USED_PART,
                        quantity=pu.quantity,
                        unit_cost=float(pu.unit_cost or 0.0),
                    )
                    if car_node and car_node in g:
                        car_attrs = g.nodes[car_node]
                        parts_used_per_model[car_attrs["model"]][pu.part_id] += pu.quantity or 1
                        parts_per_model_service[
                            (car_attrs["model"], sr.service_type or "")
                        ][pu.part_id] += pu.quantity or 1

                # Issues linked to this service
                for iss in s.execute(
                    select(IssueReported).where(IssueReported.service_id == sr.service_id)
                ).scalars():
                    iid = S.issue_id(iss.issue_category or "", iss.description or "")
                    if iid not in g:
                        g.add_node(
                            iid,
                            type=S.N_ISSUE,
                            issue_category=iss.issue_category,
                            description=iss.description,
                        )
                    g.add_edge(
                        sid,
                        iid,
                        key=f"RESOLVED_ISSUE::{iss.issue_id}",
                        type=S.E_RESOLVED_ISSUE,
                        resolved=bool(iss.resolved),
                    )
                    if car_node and car_node in g:
                        car_attrs = g.nodes[car_node]
                        issues_per_model[car_attrs["model"]][iid] += 1

    # ---------------------- Derived edges ----------------------

    # SIMILAR_TO: pairs of models that share many parts AND issues.
    models = [n for n, d in g.nodes(data=True) if d.get("type") == S.N_MODEL]
    for i, m1 in enumerate(models):
        m1_name = g.nodes[m1]["name"]
        m1_parts = set(parts_used_per_model.get(m1_name, {}).keys())
        m1_issues = set(issues_per_model.get(m1_name, {}).keys())
        for m2 in models[i + 1 :]:
            m2_name = g.nodes[m2]["name"]
            m2_parts = set(parts_used_per_model.get(m2_name, {}).keys())
            m2_issues = set(issues_per_model.get(m2_name, {}).keys())
            shared_parts = len(m1_parts & m2_parts)
            shared_issues = len(m1_issues & m2_issues)
            if shared_parts < 4 and shared_issues == 0:
                continue
            denom = max(1, len(m1_parts | m2_parts))
            score = round((shared_parts / denom) + 0.2 * shared_issues, 3)
            if score < 0.05:
                continue
            g.add_edge(m1, m2, key=S.E_SIMILAR_TO, type=S.E_SIMILAR_TO, score=score)
            g.add_edge(m2, m1, key=S.E_SIMILAR_TO, type=S.E_SIMILAR_TO, score=score)

    # COMMON_FOR: an issue is "common for" a model if it occurs ≥3 times.
    for model_name, ic in issues_per_model.items():
        for iid, freq in ic.items():
            if freq >= 3:
                g.add_edge(
                    iid,
                    S.model_id(model_name),
                    key=f"COMMON_FOR::{iid}",
                    type=S.E_COMMON_FOR,
                    frequency=freq,
                )

    # Stash aggregates onto the graph itself for the query layer to reuse.
    g.graph["aggregates"] = {
        "parts_used_per_model": {k: dict(v) for k, v in parts_used_per_model.items()},
        "issues_per_model": {k: dict(v) for k, v in issues_per_model.items()},
        "services_per_model": {k: dict(v) for k, v in services_per_model.items()},
        "cost_per_model_service": {
            f"{k[0]}|{k[1]}": v for k, v in cost_per_model_service.items()
        },
        "parts_per_model_service": {
            f"{k[0]}|{k[1]}": dict(v) for k, v in parts_per_model_service.items()
        },
    }
    return g
