"""SQLAlchemy ORM models matching the per-branch SQLite schema in README §9."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"
    customer_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    phone = Column(String)
    email = Column(String)
    city = Column(String)


class Car(Base):
    __tablename__ = "cars"
    vin = Column(String, primary_key=True)
    registration_no = Column(String, unique=True, nullable=False)
    customer_id = Column(String, ForeignKey("customers.customer_id"))
    brand = Column(String, nullable=False)
    model = Column(String, nullable=False)
    variant = Column(String)
    year = Column(Integer)
    fuel_type = Column(String)
    transmission = Column(String)

    customer = relationship("Customer")


class Technician(Base):
    __tablename__ = "technicians"
    technician_id = Column(String, primary_key=True)
    name = Column(String)
    specialization = Column(String)
    years_exp = Column(Integer)


class ServiceRecord(Base):
    __tablename__ = "service_records"
    service_id = Column(String, primary_key=True)
    vin = Column(String, ForeignKey("cars.vin"))
    technician_id = Column(String, ForeignKey("technicians.technician_id"))
    service_date = Column(Date)
    odometer_km = Column(Integer)
    service_type = Column(String)
    notes = Column(Text)
    total_cost = Column(Float)
    branch_id = Column(String)  # denormalized for cross-branch ETL


class PartsCatalog(Base):
    __tablename__ = "parts_catalog"
    part_id = Column(String, primary_key=True)
    part_name = Column(String)
    part_brand = Column(String)
    is_oem = Column(Boolean)
    unit_price = Column(Float)
    compatible_models = Column(String)  # CSV; normalized in graph layer


class PartUsage(Base):
    __tablename__ = "part_usage"
    usage_id = Column(String, primary_key=True)
    service_id = Column(String, ForeignKey("service_records.service_id"))
    part_id = Column(String, ForeignKey("parts_catalog.part_id"))
    quantity = Column(Integer)
    unit_cost = Column(Float)


class Inventory(Base):
    __tablename__ = "inventory"
    branch_id = Column(String, primary_key=True)
    part_id = Column(String, ForeignKey("parts_catalog.part_id"), primary_key=True)
    stock_qty = Column(Integer)


class IssueReported(Base):
    __tablename__ = "issues_reported"
    issue_id = Column(String, primary_key=True)
    service_id = Column(String, ForeignKey("service_records.service_id"))
    issue_category = Column(String)
    description = Column(Text)
    resolved = Column(Boolean)
