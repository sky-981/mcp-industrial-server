from datetime import datetime
from functools import cache
from uuid import UUID

from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from server.core.config import get_database_url
from server.db.models import Machine, SensorReading


class MachineStatusResponse(BaseModel):
    machine_id: UUID
    name: str
    status: str
    runtime_hours: float
    last_reading_at: datetime | None
    latest_sensors: dict[str, float] | None


@cache
def _engine() -> Engine:
    return create_engine(get_database_url())


def machine_status(machine_id: str) -> MachineStatusResponse:
    """Return the status and latest sensor reading for a machine UUID."""
    try:
        machine_uuid = UUID(machine_id)
    except ValueError:
        raise ToolError("machine_id must be a UUID") from None

    with Session(_engine()) as session:
        machine = session.get(Machine, machine_uuid)
        if machine is None:
            raise ToolError("Machine not found")

        reading = session.scalar(
            select(SensorReading)
            .where(SensorReading.machine_id == machine_uuid)
            .order_by(SensorReading.ts.desc(), SensorReading.cycle.desc())
            .limit(1)
        )
        return MachineStatusResponse(
            machine_id=machine.id,
            name=machine.name,
            status=machine.status,
            runtime_hours=machine.runtime_hours,
            last_reading_at=reading.ts if reading else None,
            latest_sensors=reading.sensors if reading else None,
        )
