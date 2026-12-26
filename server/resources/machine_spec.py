import json
from uuid import UUID

from fastmcp.exceptions import ResourceError
from fastmcp.resources.base import ResourceContent, ResourceResult
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Machine


def machine_spec(id: str) -> ResourceResult:
    """Describe a simulated machine using its factory registry fields."""
    try:
        machine_id = UUID(id)
    except ValueError:
        raise ResourceError("machine id must be a UUID") from None

    with Session(get_engine()) as session:
        machine = session.get(Machine, machine_id)
        if machine is None:
            raise ResourceError("Machine not found")
        payload = json.dumps(
            {
                "machine_id": str(machine.id),
                "name": machine.name,
                "type": machine.type,
                "line_id": str(machine.line_id),
            }
        )
    return ResourceResult([ResourceContent(payload, mime_type="application/json")])
