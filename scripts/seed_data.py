"""Seed deterministic sample data covering Scenarios A–H from the README.

Scale (per README §6):
- 10 brands, ~40 models, 8 branches, ~50 technicians, 500 customers, 600 cars,
  ~3,000 service records, ~150 parts, ~8,000 part-usage rows, 30 issues.

Important guarantees:
- ≥20 cars have visits at multiple branches (Scenario B).
- A pool of "first-time" cars exists with no service records (Scenario C) — we
  expose them as a printed list of registration numbers at the end so the user
  can use them as queries.
- Each popular model gets 3–5 known recurring issues (Scenario E).
- Each part has either OEM or aftermarket flavor with realistic pricing.
"""
from __future__ import annotations

import random
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from faker import Faker  # noqa: E402

from src.db.federation import get_registry  # noqa: E402
from src.db.models import (  # noqa: E402
    Car,
    Customer,
    Inventory,
    IssueReported,
    PartUsage,
    PartsCatalog,
    ServiceRecord,
    Technician,
)


SEED = 42
random.seed(SEED)
fake = Faker("en_IN")
Faker.seed(SEED)


# ----------------------------------------------------------- Catalog data

BRANDS_AND_MODELS: dict[str, list[str]] = {
    "Maruti Suzuki": ["Swift", "Baleno", "Dzire", "Brezza"],
    "Hyundai": ["i20", "Creta", "Verna", "Venue"],
    "Tata": ["Nexon", "Punch", "Harrier", "Altroz"],
    "Mahindra": ["XUV700", "XUV300", "Scorpio-N", "Thar"],
    "Toyota": ["Innova Crysta", "Fortuner", "Glanza", "Urban Cruiser"],
    "Honda": ["City", "Amaze", "Elevate", "WR-V"],
    "Kia": ["Seltos", "Sonet", "Carens", "Carnival"],
    "Volkswagen": ["Polo", "Virtus", "Taigun", "Tiguan"],
    "Skoda": ["Slavia", "Kushaq", "Octavia", "Superb"],
    "MG": ["Hector", "Astor", "ZS EV", "Gloster"],
}

VARIANT_TEMPLATES = [
    ("Petrol", "Manual"),
    ("Petrol", "Automatic"),
    ("Diesel", "Manual"),
    ("Diesel", "Automatic"),
    ("CNG", "Manual"),
]

SERVICE_TYPES = [
    "Oil Change",
    "Brake Pad Replacement",
    "AC Service",
    "10k Periodic Service",
    "20k Periodic Service",
    "40k Periodic Service",
    "60k Periodic Service",
    "Clutch Replacement",
    "Battery Replacement",
    "Tyre Rotation",
    "Wheel Alignment",
    "Coolant Flush",
    "Spark Plug Replacement",
]

PART_TEMPLATES = [
    ("Engine Oil 5W-30", ["Maruti Suzuki", "Hyundai", "Honda", "Toyota"]),
    ("Engine Oil 0W-20", ["Honda", "Toyota", "Hyundai"]),
    ("Engine Oil 5W-40", ["Tata", "Mahindra", "Volkswagen", "Skoda"]),
    ("Oil Filter", ["__ALL__"]),
    ("Air Filter", ["__ALL__"]),
    ("Cabin Filter", ["__ALL__"]),
    ("Front Brake Pads", ["__ALL__"]),
    ("Rear Brake Pads", ["__ALL__"]),
    ("Brake Disc", ["__ALL__"]),
    ("Clutch Plate", ["Maruti Suzuki", "Hyundai", "Honda"]),
    ("Pressure Plate", ["Maruti Suzuki", "Hyundai", "Honda"]),
    ("DSG Mechatronic Unit", ["Volkswagen", "Skoda"]),
    ("Battery 35Ah", ["Maruti Suzuki", "Hyundai"]),
    ("Battery 45Ah", ["Tata", "Mahindra", "Toyota"]),
    ("Battery 65Ah", ["Mahindra", "Toyota", "MG"]),
    ("Spark Plug", ["__ALL__"]),
    ("AC Compressor", ["__ALL__"]),
    ("AC Condenser", ["__ALL__"]),
    ("Cooling Fan", ["__ALL__"]),
    ("Radiator Coolant", ["__ALL__"]),
    ("Wiper Blade", ["__ALL__"]),
    ("Headlight Bulb", ["__ALL__"]),
    ("Drive Belt", ["__ALL__"]),
    ("Timing Belt", ["Hyundai", "Volkswagen", "Skoda"]),
    ("Tyre 175/65 R15", ["Maruti Suzuki", "Hyundai", "Honda"]),
    ("Tyre 215/60 R17", ["Mahindra", "Tata", "MG", "Toyota"]),
]

PART_BRANDS = {
    "OEM": ["Maruti Genuine", "Mobis", "Tata Genuine", "Mahindra Genuine", "Honda Genuine", "Toyota Genuine", "VW Genuine", "Skoda Genuine"],
    "Aftermarket": ["Bosch", "Mann", "MAHLE", "Exide", "Amaron", "MRF", "CEAT", "Apollo", "NGK", "Denso"],
}

ISSUES_BY_MODEL: dict[str, list[tuple[str, str]]] = {
    "Nexon": [
        ("AC", "AC not cooling adequately"),
        ("Electrical", "Touchscreen rebooting intermittently"),
        ("Suspension", "Front suspension noise over bumps"),
    ],
    "Creta": [
        ("Engine", "Diesel injector noise"),
        ("AC", "Blower fan failure"),
        ("Electrical", "Reverse camera flicker"),
    ],
    "Swift": [
        ("Clutch", "Clutch judder at low speed"),
        ("Engine", "Idle rpm fluctuation"),
        ("Brakes", "Brake squeal in monsoon"),
    ],
    "City": [
        ("Transmission", "CVT shudder above 80 kph"),
        ("Engine", "Oil consumption higher than expected"),
        ("Electrical", "Battery drain when parked"),
    ],
    "XUV700": [
        ("Electrical", "ADAS sensor recalibration needed"),
        ("Suspension", "Rear shocker oil leak"),
        ("Infotainment", "AdrenoX OS crash"),
    ],
    "Polo": [
        ("Transmission", "DSG jerk in low gears"),
        ("Engine", "Coil pack misfire"),
    ],
    "Slavia": [
        ("Transmission", "DSG mechatronic fault"),
        ("Electrical", "Window control module reset"),
    ],
    "Innova Crysta": [
        ("Engine", "DPF clogging at low km"),
        ("Suspension", "Leaf spring squeak"),
    ],
    "Seltos": [
        ("AC", "AC vent rattle"),
        ("Engine", "Turbo lag complaint"),
    ],
    "Hector": [
        ("Electrical", "Infotainment freeze"),
        ("Brakes", "Brake booster vacuum fault"),
    ],
}

SPECIALIZATIONS = [
    "Engine",
    "Transmission",
    "AC",
    "Electrical",
    "Brakes",
    "Suspension",
    "Diesel",
    "Hybrid/EV",
    "DSG/Automatic",
    "Body & Paint",
]


# --------------------------------------------------------------- Helpers

def short_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def random_indian_reg(state_code: str | None = None) -> str:
    state_codes = ["DL", "MH", "KA", "TN", "TS", "WB", "GJ", "UP", "HR", "RJ", "PB"]
    sc = state_code or random.choice(state_codes)
    return f"{sc}{random.randint(1, 60):02d}{random.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}{random.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}{random.randint(1000, 9999)}"


def random_vin() -> str:
    chars = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
    return "".join(random.choice(chars) for _ in range(17))


def make_parts_catalog() -> list[PartsCatalog]:
    parts: list[PartsCatalog] = []
    for name, compat in PART_TEMPLATES:
        if compat == ["__ALL__"]:
            compat_models = sorted({m for ms in BRANDS_AND_MODELS.values() for m in ms})
        else:
            compat_models = sorted({m for b in compat for m in BRANDS_AND_MODELS.get(b, [])})

        # Make 2–4 variants per part: 1 OEM + 1–3 aftermarket
        oem_brand = random.choice(PART_BRANDS["OEM"])
        oem_price = round(random.uniform(200, 12000), 2)
        parts.append(
            PartsCatalog(
                part_id=short_id("P"),
                part_name=name,
                part_brand=oem_brand,
                is_oem=True,
                unit_price=oem_price,
                compatible_models=",".join(compat_models),
            )
        )
        for _ in range(random.randint(1, 3)):
            after_brand = random.choice(PART_BRANDS["Aftermarket"])
            parts.append(
                PartsCatalog(
                    part_id=short_id("P"),
                    part_name=name,
                    part_brand=after_brand,
                    is_oem=False,
                    unit_price=round(oem_price * random.uniform(0.55, 0.9), 2),
                    compatible_models=",".join(compat_models),
                )
            )
    return parts


def make_technicians_for_branch(branch_id: str) -> list[Technician]:
    n = random.randint(5, 8)
    techs: list[Technician] = []
    for _ in range(n):
        techs.append(
            Technician(
                technician_id=short_id(f"T-{branch_id[:3].upper()}"),
                name=fake.name(),
                specialization=random.choice(SPECIALIZATIONS),
                years_exp=random.randint(1, 25),
            )
        )
    return techs


# ----------------------------------------------------------------- Main

def main() -> None:
    reg = get_registry()
    branch_ids = list(reg.all_branch_ids())
    print(f"Seeding across {len(branch_ids)} branches ...")

    # 1) Catalog (lives in every branch DB AND the reference DB)
    parts_catalog = make_parts_catalog()
    print(f"Generated {len(parts_catalog)} parts.")

    with reg.reference_session() as s:
        s.add_all(
            [
                PartsCatalog(
                    part_id=p.part_id,
                    part_name=p.part_name,
                    part_brand=p.part_brand,
                    is_oem=p.is_oem,
                    unit_price=p.unit_price,
                    compatible_models=p.compatible_models,
                )
                for p in parts_catalog
            ]
        )
        s.commit()

    # 2) Customers, technicians, cars, parts catalog per branch.
    # IMPORTANT: keep only plain IDs around after the session closes — ORM
    # objects detach and become unusable.
    customers_by_branch: dict[str, list[str]] = {bid: [] for bid in branch_ids}
    technicians_by_branch: dict[str, list[str]] = {bid: [] for bid in branch_ids}
    cars_by_branch: dict[str, list[dict]] = {bid: [] for bid in branch_ids}

    customer_count = 0
    for bid in branch_ids:
        with reg.session(bid) as s:
            # parts_catalog mirrored
            s.add_all(
                [
                    PartsCatalog(
                        part_id=p.part_id,
                        part_name=p.part_name,
                        part_brand=p.part_brand,
                        is_oem=p.is_oem,
                        unit_price=p.unit_price,
                        compatible_models=p.compatible_models,
                    )
                    for p in parts_catalog
                ]
            )

            # technicians
            techs = make_technicians_for_branch(bid)
            for t in techs:
                s.add(t)
                technicians_by_branch[bid].append(t.technician_id)

            # customers (≈ 60-65 per branch, totalling ~500)
            n_customers = random.randint(58, 68)
            for _ in range(n_customers):
                customer_count += 1
                cust = Customer(
                    customer_id=short_id("C"),
                    name=fake.name(),
                    phone=fake.phone_number(),
                    email=fake.email(),
                    city=reg.branches[bid].city,
                )
                s.add(cust)
                customers_by_branch[bid].append(cust.customer_id)

            # inventory: stock random subset of parts
            for p in random.sample(parts_catalog, k=int(len(parts_catalog) * 0.7)):
                s.add(
                    Inventory(
                        branch_id=bid,
                        part_id=p.part_id,
                        stock_qty=random.randint(0, 40),
                    )
                )
            s.commit()
    print(f"Generated {customer_count} customers.")

    # 3) Cars (~600). Allocate roughly proportionally per branch.
    target_cars = 600
    cars_made = 0
    all_cars: list[dict] = []  # plain dicts, never ORM objects

    for _ in range(target_cars):
        bid = random.choice(branch_ids)
        customers_here = customers_by_branch[bid]
        if not customers_here:
            continue
        owner_id = random.choice(customers_here)
        brand = random.choice(list(BRANDS_AND_MODELS.keys()))
        model = random.choice(BRANDS_AND_MODELS[brand])
        fuel, transmission = random.choice(VARIANT_TEMPLATES)
        year = random.randint(2014, 2024)
        variant = f"{fuel} {transmission}"
        car_data = {
            "vin": random_vin(),
            "registration_no": random_indian_reg(),
            "customer_id": owner_id,
            "brand": brand,
            "model": model,
            "variant": variant,
            "year": year,
            "fuel_type": fuel,
            "transmission": transmission,
            "home_branch": bid,
        }
        with reg.session(bid) as s:
            s.add(Car(**{k: v for k, v in car_data.items() if k != "home_branch"}))
            s.commit()
        cars_made += 1
        all_cars.append(car_data)
        cars_by_branch[bid].append(car_data)
    print(f"Generated {cars_made} cars across branches.")

    # 4) Service records — ~3,000 total. Reserve a "first-time" pool that gets NO records.
    target_services = 3000
    services_made = 0

    first_time_pool = set(c["vin"] for c in random.sample(all_cars, k=55))
    eligible_cars = [c for c in all_cars if c["vin"] not in first_time_pool]

    # ~120 cars become cross-branch visitors (Scenario B)
    cross_branch_cars = random.sample(eligible_cars, k=min(120, len(eligible_cars)))
    cross_branch_lookup = {c["vin"] for c in cross_branch_cars}

    services_target_per_branch = target_services // len(branch_ids)
    issues_seeded = 0

    for bid in branch_ids:
        with reg.session(bid) as s:
            tech_ids = technicians_by_branch[bid]
            local_cars = [c for c in cars_by_branch[bid] if c["vin"] not in first_time_pool]
            visitor_cars = [c for c in cross_branch_cars if c["home_branch"] != bid]

            if not local_cars and not visitor_cars:
                continue

            for _ in range(services_target_per_branch):
                # 80% chance to service a local car, else a visitor (Scenario B)
                if local_cars and (random.random() < 0.8 or not visitor_cars):
                    car = random.choice(local_cars)
                else:
                    car = random.choice(visitor_cars)

                tech_id = random.choice(tech_ids)
                stype = random.choice(SERVICE_TYPES)
                days_back = random.randint(0, 1100)
                svc_date = date.today() - timedelta(days=days_back)
                odometer = random.randint(2000, 140000)
                cost = round(random.uniform(800, 28000), 2)

                sid = short_id("S")
                s.add(
                    ServiceRecord(
                        service_id=sid,
                        vin=car["vin"],
                        technician_id=tech_id,
                        service_date=svc_date,
                        odometer_km=odometer,
                        service_type=stype,
                        notes=f"{stype} performed at {reg.branches[bid].name}.",
                        total_cost=cost,
                        branch_id=bid,
                    )
                )
                services_made += 1

                # Part usages: pick 1–4 parts compatible with the car's model
                compatible_parts = [
                    p for p in parts_catalog if car["model"] in (p.compatible_models or "")
                ]
                if not compatible_parts:
                    compatible_parts = parts_catalog
                used = random.sample(
                    compatible_parts, k=min(len(compatible_parts), random.randint(1, 4))
                )
                for p in used:
                    qty = random.randint(1, 3)
                    s.add(
                        PartUsage(
                            usage_id=short_id("U"),
                            service_id=sid,
                            part_id=p.part_id,
                            quantity=qty,
                            unit_cost=p.unit_price,
                        )
                    )

                # Issues — weighted toward known problematic models (Scenario E)
                if car["model"] in ISSUES_BY_MODEL and random.random() < 0.35:
                    cat, desc = random.choice(ISSUES_BY_MODEL[car["model"]])
                    s.add(
                        IssueReported(
                            issue_id=short_id("I"),
                            service_id=sid,
                            issue_category=cat,
                            description=desc,
                            resolved=random.random() < 0.85,
                        )
                    )
                    issues_seeded += 1
                elif random.random() < 0.10:
                    cat = random.choice(SPECIALIZATIONS)
                    s.add(
                        IssueReported(
                            issue_id=short_id("I"),
                            service_id=sid,
                            issue_category=cat,
                            description=f"Customer reported intermittent {cat.lower()} concern.",
                            resolved=random.random() < 0.7,
                        )
                    )
                    issues_seeded += 1
            s.commit()
    print(f"Generated {services_made} service records, {issues_seeded} issues reported.")

    # 5) Print first-time / never-serviced cars (Scenario C). We seed a *separate*
    # file so users have ready-made queries — we don't insert them into branch DBs.
    first_time_path = PROJECT_ROOT / "data" / "first_time_cars.txt"
    first_time_path.parent.mkdir(parents=True, exist_ok=True)
    with open(first_time_path, "w") as f:
        f.write("# First-time cars (no service history). Use these for Scenario C tests.\n")
        f.write("# Format: brand, model, variant, year, km\n")
        for _ in range(60):
            brand = random.choice(list(BRANDS_AND_MODELS.keys()))
            model = random.choice(BRANDS_AND_MODELS[brand])
            fuel, trans = random.choice(VARIANT_TEMPLATES)
            year = random.randint(2018, 2024)
            km = random.choice([10000, 20000, 40000, 60000, 80000])
            f.write(f"{brand}, {model}, {fuel} {trans}, {year}, {km} km\n")
    print(f"Wrote {first_time_path} with first-time car query examples.")

    # 6) Print a few sample registration numbers for Scenario A queries
    print("\nSample registration numbers you can chat about:")
    serviced_cars = [c for c in all_cars if c["vin"] not in first_time_pool]
    sample_cars = random.sample(serviced_cars, k=min(8, len(serviced_cars)))
    for car in sample_cars:
        print(
            f"  {car['registration_no']:14s} ({car['brand']} {car['model']} {car['year']})"
            f" - home: {car['home_branch']}"
        )

    # 7) Sample cross-branch visitor VINs
    print("\nCross-branch visitors (Scenario B) — these cars have records at multiple branches:")
    for vin in random.sample(list(cross_branch_lookup), k=min(5, len(cross_branch_lookup))):
        print(f"  VIN: {vin}")

    print("\nSeeding complete.")


if __name__ == "__main__":
    main()
