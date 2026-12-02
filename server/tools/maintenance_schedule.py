from datetime import UTC, date, datetime, time
from typing import Literal
from uuid import UUID

from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Machine, MaintenanceLog, MaintenancePlan


class MaintenanceEntry(BaseModel):
    machine_id: UUID
    event_type: str
    at: datetime
    status: Literal["logged", "planned", "overdue"]


class MaintenanceScheduleResponse(BaseModel):
    plans: list[MaintenanceEntry]
    history: list[MaintenanceEntry]


def maintenance_schedule(
    machine_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> MaintenanceScheduleResponse:
    """List maintenance plans and history, optionally filtered by machine and UTC dates."""
    if start_date and end_date and start_date > end_date:
        raise ToolError("start_date must be on or before end_date")

    plans = select(MaintenancePlan)
    logs = select(MaintenanceLog)
    if machine_id is not None:
        plans = plans.where(MaintenancePlan.machine_id == machine_id)
        logs = logs.where(MaintenanceLog.machine_id == machine_id)
    if start_date:
        start = datetime.combine(start_date, time.min, UTC)
        plans = plans.where(MaintenancePlan.scheduled_at >= start)
        logs = logs.where(MaintenanceLog.created_at >= start)
    if end_date:
        end = datetime.combine(end_date, time.max, UTC)
        plans = plans.where(MaintenancePlan.scheduled_at <= end)
        logs = logs.where(MaintenanceLog.created_at <= end)

    now = datetime.now(UTC)
    with Session(get_engine()) as session:
        if machine_id is not None and session.get(Machine, machine_id) is None:
            raise ToolError("Machine not found")
        return MaintenanceScheduleResponse(
            plans=[
                MaintenanceEntry(
                    machine_id=row.machine_id,
                    event_type=row.event_type,
                    at=row.scheduled_at,
                    status="planned" if row.scheduled_at >= now else "overdue",
                )
                for row in session.scalars(
                    plans.order_by(MaintenancePlan.scheduled_at, MaintenancePlan.id)
                )
            ],
            history=[
                MaintenanceEntry(
                    machine_id=row.machine_id,
                    event_type=row.event_type,
                    at=row.created_at,
                    status="logged",
                )
                for row in session.scalars(
                    logs.order_by(MaintenanceLog.created_at.desc(), MaintenanceLog.id)
                )
            ],
        )
