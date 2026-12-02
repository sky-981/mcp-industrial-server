import os
from uuid import uuid4

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from data_generator.generate import generate_cycle, seed_id
from server.db.models import (
    Base,
    EnergyReading,
    Inventory,
    Machine,
    MaintenanceLog,
    ProductionLine,
    QualityRecord,
    SensorReading,
    Shift,
)


@pytest.mark.skipif(os.getenv("TEST_GENERATOR_DB") != "1", reason="requires PostgreSQL")
def test_repeat_cycle():
    load_dotenv()
    schema = f"generator_test_{uuid4().hex}"
    with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
        # Closing this transaction rolls back the temporary schema and all its rows.
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn) as session:
            generate_cycle(session)
            generate_cycle(session, spike_unit=2)
            for model, count in [
                (ProductionLine, 2),
                (Machine, 6),
                (Inventory, 6),
                (MaintenanceLog, 6),
                (EnergyReading, 6),
                (Shift, 2),
                (QualityRecord, 2),
                (SensorReading, 12),
            ]:
                assert session.scalar(select(func.count()).select_from(model)) == count
            readings = session.scalars(
                select(SensorReading)
                .where(SensorReading.machine_id == seed_id("machine-2"))
                .order_by(SensorReading.cycle)
            ).all()
            assert [row.cycle for row in readings] == [1, 2]
            assert (
                readings[1].sensors["temperature_c"]
                > readings[0].sensors["temperature_c"] + 20
            )
