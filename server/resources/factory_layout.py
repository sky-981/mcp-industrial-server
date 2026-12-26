import json

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from server.db.engine import get_engine
from server.db.models import ProductionLine


def factory_layout() -> str:
    """List production lines and their machines."""
    with Session(get_engine()) as session:
        lines = session.scalars(
            select(ProductionLine)
            .options(selectinload(ProductionLine.machines))
            .order_by(ProductionLine.name, ProductionLine.id)
        )
        return json.dumps(
            {
                "lines": [
                    {
                        "line_id": str(line.id),
                        "name": line.name,
                        "machines": [
                            {"machine_id": str(machine.id), "name": machine.name}
                            for machine in sorted(
                                line.machines, key=lambda m: (m.name, m.id)
                            )
                        ],
                    }
                    for line in lines
                ]
            }
        )
