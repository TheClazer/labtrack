"""SQLAlchemy ORM mapping of the LabTrack relational schema (database/01_schema.sql).

The schema itself is created from the SQL files, not from these classes,
so constraints, triggers and procedures stay in one authoritative place.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DECIMAL, Date, DateTime, Enum, ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("student", "faculty", "lab_assistant", "technician", "incharge", "admin")
EQUIPMENT_STATUS = ("working", "under_repair", "out_of_service", "retired")
FAILURE_TYPES = ("electrical", "mechanical", "software", "display", "network", "power_supply",
                 "calibration", "overheating", "physical_damage", "other")
SEVERITIES = ("low", "medium", "high", "critical")
REPORT_STATUS = ("reported", "assigned", "in_progress", "resolved", "closed")
OUTCOMES = ("pending", "repaired", "replaced", "partially_repaired", "not_repairable")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "Users"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    department: Mapped[str | None] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(Enum(*ROLES))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default="CURRENT_TIMESTAMP")


class Laboratory(Base):
    __tablename__ = "Laboratories"
    lab_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lab_name: Mapped[str] = mapped_column(String(100))
    department: Mapped[str] = mapped_column(String(80))
    building: Mapped[str] = mapped_column(String(60))
    room_number: Mapped[str] = mapped_column(String(20))
    incharge_id: Mapped[int | None] = mapped_column(ForeignKey("Users.user_id"))
    incharge: Mapped[User | None] = relationship()


class Equipment(Base):
    __tablename__ = "Equipment"
    equipment_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lab_id: Mapped[int] = mapped_column(ForeignKey("Laboratories.lab_id"))
    equipment_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(50))
    manufacturer: Mapped[str] = mapped_column(String(80))
    model_number: Mapped[str] = mapped_column(String(60))
    serial_number: Mapped[str] = mapped_column(String(60), unique=True)
    purchase_date: Mapped[date] = mapped_column(Date)
    warranty_expiry: Mapped[date | None] = mapped_column(Date)
    equipment_status: Mapped[str] = mapped_column(Enum(*EQUIPMENT_STATUS), default="working")
    lab: Mapped[Laboratory] = relationship()


class FailureReport(Base):
    __tablename__ = "Failure_Reports"
    failure_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("Equipment.equipment_id"))
    reported_by: Mapped[int] = mapped_column(ForeignKey("Users.user_id"))
    reported_date: Mapped[date] = mapped_column(Date)
    failure_type: Mapped[str] = mapped_column(Enum(*FAILURE_TYPES))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Enum(*SEVERITIES))
    report_status: Mapped[str] = mapped_column(Enum(*REPORT_STATUS), default="reported")


class Vendor(Base):
    __tablename__ = "Vendors"
    vendor_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_name: Mapped[str] = mapped_column(String(120), unique=True)
    contact_email: Mapped[str] = mapped_column(String(120))
    contact_number: Mapped[str] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(255))


class Technician(Base):
    __tablename__ = "Technicians"
    technician_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    specialization: Mapped[str] = mapped_column(String(80))
    contact_number: Mapped[str] = mapped_column(String(20))
    technician_type: Mapped[str] = mapped_column(Enum("internal", "external"))
    vendor_id: Mapped[int | None] = mapped_column(ForeignKey("Vendors.vendor_id"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("Users.user_id"), unique=True)
    vendor: Mapped[Vendor | None] = relationship()


class Repair(Base):
    __tablename__ = "Repairs"
    repair_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    failure_id: Mapped[int] = mapped_column(ForeignKey("Failure_Reports.failure_id"))
    technician_id: Mapped[int] = mapped_column(ForeignKey("Technicians.technician_id"))
    start_date: Mapped[date] = mapped_column(Date)
    completion_date: Mapped[date | None] = mapped_column(Date)
    action_taken: Mapped[str | None] = mapped_column(Text)
    repair_cost: Mapped[Decimal] = mapped_column(DECIMAL(10, 2), default=0)
    repair_outcome: Mapped[str] = mapped_column(Enum(*OUTCOMES), default="pending")


class SparePart(Base):
    __tablename__ = "Spare_Parts"
    part_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_name: Mapped[str] = mapped_column(String(100))
    part_number: Mapped[str] = mapped_column(String(50), unique=True)
    unit_cost: Mapped[Decimal] = mapped_column(DECIMAL(10, 2))


class RepairPart(Base):
    __tablename__ = "Repair_Parts"
    repair_id: Mapped[int] = mapped_column(ForeignKey("Repairs.repair_id"), primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("Spare_Parts.part_id"), primary_key=True)
    quantity_used: Mapped[int] = mapped_column(SmallInteger, default=1)
