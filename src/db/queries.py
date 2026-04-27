"""Canned SQL helpers used by the agent tools.

These wrap the federation layer so callers don't need to know which branch
holds the data.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from src.db.federation import get_registry
from src.db.models import (
    Car,
    Customer,
    Inventory,
    IssueReported,
    PartUsage,
    PartsCatalog,
    ServiceRecord,
    Technician,
)


# --------------------------------------------------------------------- Cars

def find_car(reg_or_vin: str) -> dict[str, Any] | None:
    """Locate a car by registration number or VIN across every branch.

    Returns the car details + the branch_id of the first branch that has it.
    """
    reg_or_vin = reg_or_vin.strip().upper()
    reg = get_registry()
    for bid in reg.all_branch_ids():
        with reg.session(bid) as s:
            stmt = select(Car).where(
                (Car.vin == reg_or_vin) | (Car.registration_no == reg_or_vin)
            )
            car = s.execute(stmt).scalars().first()
            if car is None:
                continue
            owner = (
                s.execute(
                    select(Customer).where(Customer.customer_id == car.customer_id)
                )
                .scalars()
                .first()
            )
            return {
                "vin": car.vin,
                "registration_no": car.registration_no,
                "brand": car.brand,
                "model": car.model,
                "variant": car.variant,
                "year": car.year,
                "fuel_type": car.fuel_type,
                "transmission": car.transmission,
                "owning_branch": bid,
                "customer": (
                    {
                        "customer_id": owner.customer_id,
                        "name": owner.name,
                        "phone": owner.phone,
                        "email": owner.email,
                        "city": owner.city,
                    }
                    if owner
                    else None
                ),
            }
    return None


# ---------------------------------------------------------- Service history

def get_service_history(vin: str) -> list[dict[str, Any]]:
    """Return chronological service history for a VIN, federated across branches."""
    vin = vin.strip().upper()
    reg = get_registry()
    rows: list[dict[str, Any]] = []

    for bid in reg.all_branch_ids():
        with reg.session(bid) as s:
            services = (
                s.execute(
                    select(ServiceRecord)
                    .where(ServiceRecord.vin == vin)
                    .order_by(ServiceRecord.service_date.asc())
                )
                .scalars()
                .all()
            )
            for sr in services:
                tech = (
                    s.execute(
                        select(Technician).where(
                            Technician.technician_id == sr.technician_id
                        )
                    )
                    .scalars()
                    .first()
                )
                parts = (
                    s.execute(
                        select(PartUsage, PartsCatalog)
                        .join(PartsCatalog, PartsCatalog.part_id == PartUsage.part_id)
                        .where(PartUsage.service_id == sr.service_id)
                    )
                    .all()
                )
                issues = (
                    s.execute(
                        select(IssueReported).where(
                            IssueReported.service_id == sr.service_id
                        )
                    )
                    .scalars()
                    .all()
                )
                rows.append(
                    {
                        "service_id": sr.service_id,
                        "branch_id": bid,
                        "service_date": sr.service_date.isoformat()
                        if sr.service_date
                        else None,
                        "odometer_km": sr.odometer_km,
                        "service_type": sr.service_type,
                        "notes": sr.notes,
                        "total_cost": sr.total_cost,
                        "technician": tech.name if tech else None,
                        "parts_used": [
                            {
                                "part_name": p.part_name,
                                "part_brand": p.part_brand,
                                "is_oem": p.is_oem,
                                "quantity": pu.quantity,
                                "unit_cost": pu.unit_cost,
                            }
                            for pu, p in parts
                        ],
                        "issues_reported": [
                            {
                                "issue_category": i.issue_category,
                                "description": i.description,
                                "resolved": i.resolved,
                            }
                            for i in issues
                        ],
                    }
                )
    rows.sort(key=lambda r: r["service_date"] or "")
    return rows


# ---------------------------------------------------------------- Inventory

def check_inventory(branch_id: str, part_name: str) -> list[dict[str, Any]]:
    """Stock at a single branch for parts whose name matches `part_name` (substring, case-insensitive)."""
    reg = get_registry()
    if branch_id not in reg.branches:
        return []
    needle = part_name.strip().lower()
    with reg.session(branch_id) as s:
        rows = (
            s.execute(
                select(Inventory, PartsCatalog).join(
                    PartsCatalog, PartsCatalog.part_id == Inventory.part_id
                )
                .where(Inventory.branch_id == branch_id)
            )
            .all()
        )
        out: list[dict[str, Any]] = []
        for inv, p in rows:
            if needle in (p.part_name or "").lower():
                out.append(
                    {
                        "part_id": p.part_id,
                        "part_name": p.part_name,
                        "part_brand": p.part_brand,
                        "is_oem": p.is_oem,
                        "stock_qty": inv.stock_qty,
                        "unit_price": p.unit_price,
                    }
                )
        return out


# ---------------------------------------------------------------- Technicians

def top_technician_for_specialization(
    branch_id: str, specialization: str
) -> dict[str, Any] | None:
    """Pick the technician at a branch with the most service records matching a specialization."""
    reg = get_registry()
    if branch_id not in reg.branches:
        return None
    needle = specialization.strip().lower()
    with reg.session(branch_id) as s:
        techs = s.execute(select(Technician)).scalars().all()
        scored: list[tuple[Technician, int]] = []
        for t in techs:
            matches_spec = needle in (t.specialization or "").lower()
            count = (
                s.execute(
                    select(ServiceRecord).where(
                        ServiceRecord.technician_id == t.technician_id
                    )
                )
                .scalars()
                .all()
            )
            relevant = sum(
                1 for sr in count if needle in (sr.service_type or "").lower()
            )
            score = relevant + (5 if matches_spec else 0) + (t.years_exp or 0)
            scored.append((t, score))
        if not scored:
            return None
        scored.sort(key=lambda x: x[1], reverse=True)
        best, score = scored[0]
        return {
            "technician_id": best.technician_id,
            "name": best.name,
            "specialization": best.specialization,
            "years_exp": best.years_exp,
            "score": score,
        }
