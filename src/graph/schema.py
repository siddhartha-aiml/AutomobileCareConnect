"""Node-type and edge-type vocabulary for the knowledge graph."""
from __future__ import annotations


# Node types
N_BRAND = "Brand"
N_MODEL = "Model"
N_CAR = "Car"
N_CUSTOMER = "Customer"
N_BRANCH = "Branch"
N_TECHNICIAN = "Technician"
N_SERVICE = "ServiceRecord"
N_SERVICE_TYPE = "ServiceType"
N_PART = "Part"
N_ISSUE = "Issue"

# Edge types (relations)
E_OF_MODEL = "OF_MODEL"
E_OF_BRAND = "OF_BRAND"
E_OWNED_BY = "OWNED_BY"
E_SERVICED_AT = "SERVICED_AT"
E_PERFORMED_ON = "PERFORMED_ON"
E_AT_BRANCH = "AT_BRANCH"
E_BY_TECHNICIAN = "BY_TECHNICIAN"
E_INCLUDED_SERVICE = "INCLUDED_SERVICE"
E_USED_PART = "USED_PART"
E_RESOLVED_ISSUE = "RESOLVED_ISSUE"
E_COMPATIBLE_WITH = "COMPATIBLE_WITH"
E_SIMILAR_TO = "SIMILAR_TO"
E_COMMON_FOR = "COMMON_FOR"


def brand_id(name: str) -> str:
    return f"brand::{name}"


def model_id(name: str) -> str:
    return f"model::{name}"


def car_id(vin: str) -> str:
    return f"car::{vin}"


def customer_id(cid: str) -> str:
    return f"customer::{cid}"


def branch_id(bid: str) -> str:
    return f"branch::{bid}"


def technician_id(tid: str) -> str:
    return f"tech::{tid}"


def service_id(sid: str) -> str:
    return f"service::{sid}"


def service_type_id(name: str) -> str:
    return f"servicetype::{name}"


def part_id(pid: str) -> str:
    return f"part::{pid}"


def issue_id(category: str, description: str) -> str:
    # Issues collapse on (category, description) to reduce duplicates
    key = f"{category}::{description}".lower().replace(" ", "_")
    return f"issue::{key}"
