from uuid import UUID

from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Inventory


class InventoryItem(BaseModel):
    part_id: str
    machine_id: UUID
    quantity: int
    location: str
    reorder_needed: bool


class InventoryCheckResponse(BaseModel):
    items: list[InventoryItem]


def inventory_check(
    part_id: str | None = None, machine_id: str | None = None
) -> InventoryCheckResponse:
    """Look up stock by either a part code or a machine UUID."""
    if (part_id is None) == (machine_id is None):
        raise ToolError("Provide exactly one of part_id or machine_id")

    query = select(Inventory)
    if part_id is not None:
        part_id = part_id.strip()
        if not part_id:
            raise ToolError("part_id must not be blank")
        query = query.where(Inventory.part_id == part_id)
    elif machine_id is not None:
        try:
            machine_uuid = UUID(machine_id)
        except ValueError:
            raise ToolError("machine_id must be a UUID") from None
        query = query.where(Inventory.machine_id == machine_uuid)

    with Session(get_engine()) as session:
        rows = session.scalars(
            query.order_by(Inventory.part_id, Inventory.location, Inventory.id)
        )
        return InventoryCheckResponse(
            items=[
                InventoryItem(
                    part_id=row.part_id,
                    machine_id=row.machine_id,
                    quantity=row.quantity,
                    location=row.location,
                    reorder_needed=row.quantity <= row.reorder_level,
                )
                for row in rows
            ]
        )
