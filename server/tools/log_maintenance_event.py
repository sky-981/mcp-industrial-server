from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastmcp.exceptions import ToolError
from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Machine, MaintenanceLog, ToolCallLog


class MaintenanceEventType(StrEnum):
    INSPECTION = "inspection"
    REPAIR = "repair"
    REPLACEMENT = "replacement"
    SERVICE = "service"


class MaintenanceEventResponse(BaseModel):
    record_id: UUID
    status: Literal["recorded"] = "recorded"


def log_maintenance_event(
    machine_id: UUID,
    event_type: MaintenanceEventType,
    notes: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ],
    technician: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ],
) -> MaintenanceEventResponse:
    """Record completed maintenance for an existing machine."""
    if "\x00" in notes or "\x00" in technician:
        raise ToolError("notes and technician must not contain null characters")
    record_id = uuid4()
    now = datetime.now(UTC)
    with Session(get_engine()) as session, session.begin():
        if session.get(Machine, machine_id) is None:
            raise ToolError("Machine not found")
        session.add(
            MaintenanceLog(
                id=record_id,
                machine_id=machine_id,
                event_type=event_type.value,
                notes=notes,
                technician=technician,
                created_at=now,
            )
        )
        # Roll back the maintenance event if its audit entry cannot be saved.
        session.add(
            ToolCallLog(
                tool_name="log_maintenance_event",
                input={"machine_id": str(machine_id), "event_type": event_type.value},
                output_summary={"record_id": str(record_id)},
                success=True,
                created_at=now,
            )
        )
    return MaintenanceEventResponse(record_id=record_id)
