import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.db.base import Base


class ProductionLine(Base):
    __tablename__ = "production_lines"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    target_oee: Mapped[float]

    machines: Mapped[list["Machine"]] = relationship(back_populates="line")


class Machine(Base):
    __tablename__ = "machines"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50))
    line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("production_lines.id"))
    runtime_hours: Mapped[float] = mapped_column(default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="running")

    line: Mapped["ProductionLine"] = relationship(back_populates="machines")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("ix_sensor_readings_machine_ts", "machine_id", "ts"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    cycle: Mapped[int] = mapped_column(Integer)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sensors: Mapped[dict] = mapped_column(JSONB)


class MaintenanceLog(Base):
    __tablename__ = "maintenance_logs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    event_type: Mapped[str] = mapped_column(String(50))
    notes: Mapped[str] = mapped_column(Text)
    technician: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )


class MaintenancePlan(Base):
    __tablename__ = "maintenance_plans"
    __table_args__ = (
        Index("ix_maintenance_plans_machine_schedule", "machine_id", "scheduled_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    event_type: Mapped[str] = mapped_column(String(50))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # no separate parts catalog table in scope, so this is a plain code, not a foreign key
    part_id: Mapped[str] = mapped_column(String(50))
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(100))
    reorder_level: Mapped[int] = mapped_column(Integer)


class Shift(Base):
    __tablename__ = "shifts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("production_lines.id"))
    shift_date: Mapped[date] = mapped_column(Date)
    crew: Mapped[str] = mapped_column(String(50))
    slot: Mapped[str] = mapped_column(String(20))


class EnergyReading(Base):
    __tablename__ = "energy_readings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kwh: Mapped[float]


class QualityRecord(Base):
    __tablename__ = "quality_records"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("production_lines.id"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    produced: Mapped[int] = mapped_column(Integer)
    defects: Mapped[int] = mapped_column(Integer)


class ApiClient(Base):
    __tablename__ = "api_clients"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    key_hash: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(50))
    allowed_tools: Mapped[list[str]] = mapped_column(JSONB, default=list)


class ToolCallLog(Base):
    __tablename__ = "tool_call_logs"
    __table_args__ = (
        Index("ix_tool_call_logs_client_created", "client_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # nullable until auth (P4) always sets it; early tool calls have no client identity yet
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("api_clients.id"), nullable=True
    )
    tool_name: Mapped[str] = mapped_column(String(100))
    input: Mapped[dict] = mapped_column(JSONB)
    output_summary: Mapped[dict] = mapped_column(JSONB)
    success: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
