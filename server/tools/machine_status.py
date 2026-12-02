from datetime import datetime
from uuid import UUID

from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Machine, SensorReading


class MachineStatusResponse(BaseModel):
    machine_id: UUID
    name: str
    status: str
    runtime_hours: float
    last_reading_at: datetime | None
    latest_sensors: dict[str, float] | None


def machine_status(machine_id: str) -> MachineStatusResponse:
    """Return the status and latest sensor reading for a machine UUID."""
    try:
        machine_uuid = UUID(machine_id)
    except ValueError:
        raise ToolError("machine_id must be a UUID") from None

    with Session(get_engine()) as session:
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
