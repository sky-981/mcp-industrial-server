from uuid import UUID

from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import ProductionLine, QualityRecord


class ProductionMetricsResponse(BaseModel):
    line_id: UUID | None
    produced: int
    defects: int
    good_units: int
    defect_rate: float | None


def production_metrics(line_id: UUID | None = None) -> ProductionMetricsResponse:
    """Return all-time production counts and defect fraction, optionally for one line."""
    query = select(
        func.coalesce(func.sum(QualityRecord.produced), 0),
        func.coalesce(func.sum(QualityRecord.defects), 0),
    )
    if line_id is not None:
        query = query.where(QualityRecord.line_id == line_id)

    with Session(get_engine()) as session:
        if line_id is not None and session.get(ProductionLine, line_id) is None:
            raise ToolError("Production line not found")
        produced, defects = session.execute(query).one()

    return ProductionMetricsResponse(
        line_id=line_id,
        produced=produced,
        defects=defects,
        good_units=produced - defects,
        defect_rate=defects / produced if produced else None,
    )
