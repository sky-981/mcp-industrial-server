import logging
import os
from functools import cache
from pathlib import Path
from uuid import UUID

from dotenv import load_dotenv
from fastmcp.exceptions import ToolError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.engine import get_engine
from server.db.models import Machine, SensorReading
from server.ml.model_loader import RulModel, load_rul_model

logger = logging.getLogger(__name__)


class SensorContribution(BaseModel):
    sensor: str
    rul_contribution_cycles: float


class FailureRiskResponse(BaseModel):
    machine_id: UUID
    cycle: int
    predicted_rul_cycles: float
    top_contributing_sensors: list[SensorContribution]


@cache
def _get_model() -> RulModel:
    load_dotenv()
    model_dir = os.getenv("RUL_MODEL_DIR")
    pipeline_path = os.getenv("RUL_PIPELINE_PATH")
    if not model_dir or not pipeline_path:
        raise ToolError("risk_unavailable: RUL model is not configured")
    try:
        return load_rul_model(Path(model_dir), Path(pipeline_path))
    except Exception as exc:
        logger.warning("RUL model load failed (%s)", type(exc).__name__)
        raise ToolError("risk_unavailable: RUL model could not be loaded") from None


def predict_failure_risk(machine_id: UUID) -> FailureRiskResponse:
    """Estimate remaining useful life in cycles and show local sensor contributions."""
    with Session(get_engine()) as session:
        if session.get(Machine, machine_id) is None:
            raise ToolError("Machine not found")

        model = _get_model()
        readings = session.scalars(
            select(SensorReading)
            .where(SensorReading.machine_id == machine_id)
            .order_by(SensorReading.ts.desc(), SensorReading.cycle.desc())
            .limit(model.minimum_cycles)
        ).all()
        if len(readings) < model.minimum_cycles:
            raise ToolError(f"At least {model.minimum_cycles} readings are required")

        window = [{**reading.sensors, "cycle": reading.cycle} for reading in readings]
        cycle = readings[0].cycle

    try:
        rul, contributions = model.explain_latest(window)
    except Exception as exc:
        logger.warning("RUL prediction failed (%s)", type(exc).__name__)
        raise ToolError("risk_unavailable: RUL prediction failed") from None

    return FailureRiskResponse(
        machine_id=machine_id,
        cycle=cycle,
        predicted_rul_cycles=rul,
        top_contributing_sensors=[
            SensorContribution(sensor=sensor, rul_contribution_cycles=value)
            for sensor, value in contributions
        ],
    )
