import argparse
import os
from datetime import datetime, timedelta, timezone
from math import exp
from random import Random
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from server.db.models import (
    EnergyReading,
    Inventory,
    Machine,
    MaintenanceLog,
    MaintenancePlan,
    ProductionLine,
    QualityRecord,
    SensorReading,
    Shift,
)

# FD001 unit 1 endpoints anchor the synthetic channels to the input scale.
START = (
    518.67,
    641.82,
    1589.70,
    1400.60,
    14.62,
    21.61,
    554.36,
    2388.06,
    9046.19,
    1.30,
    47.47,
    521.66,
    2388.02,
    8138.62,
    8.4195,
    0.03,
    392,
    2388,
    100,
    39.06,
    23.4190,
)
END = (
    518.67,
    643.54,
    1601.41,
    1427.20,
    14.62,
    21.61,
    551.25,
    2388.32,
    9033.22,
    1.30,
    48.25,
    520.08,
    2388.32,
    8110.93,
    8.5113,
    0.03,
    396,
    2388,
    100,
    38.48,
    22.9649,
)


def seed_id(name: str):
    return uuid5(NAMESPACE_URL, f"mcp-industrial-server/factory/{name}")


def sensor_values(unit: int, cycle: int) -> dict[str, float]:
    rng = Random(f"{unit}/{cycle}")
    wear = 1 - exp(-cycle / (160 + 8 * unit))
    values = {
        f"sensor_{i}": round(a + (b - a) * (wear + rng.uniform(-0.04, 0.04)), 5)
        for i, (a, b) in enumerate(zip(START, END), 1)
    }
    values.update(
        unit_id=unit,
        op_setting_1=round(rng.uniform(-0.002, 0.002), 5),
        op_setting_2=round(rng.uniform(-0.0005, 0.0005), 5),
        op_setting_3=100,
        temperature_c=round(55 + unit + 18 * wear + rng.uniform(-0.2, 0.2), 2),
        vibration_mm_s=round(1 + 3 * wear + rng.uniform(-0.05, 0.05), 3),
        rpm=round(1500 - 35 * wear + rng.uniform(-2, 2)),
    )
    return values


def inject_anomaly(values: dict[str, float]) -> None:
    values["temperature_c"] += 25
    values["vibration_mm_s"] += 6


def generate_cycle(session: Session, spike_unit: int | None = None) -> None:
    # Serialize generator runs so overlapping jobs cannot allocate the same cycle.
    session.execute(text("SELECT pg_advisory_xact_lock(713030)"))
    now = datetime.now(timezone.utc)
    for group in range(2):
        line_id = seed_id(f"line-{group}")
        if session.get(ProductionLine, line_id) is None:
            session.add(
                ProductionLine(
                    id=line_id, name=f"Assembly {group + 1}", target_oee=0.85
                )
            )
            session.flush()
            session.add_all(
                [
                    Shift(
                        line_id=line_id,
                        shift_date=now.date(),
                        crew=f"Team {group + 1}",
                        slot="day",
                    ),
                    QualityRecord(
                        line_id=line_id, ts=now, produced=120, defects=2 + group
                    ),
                ]
            )
        for unit in range(3 * group + 1, 3 * group + 4):
            machine_id = seed_id(f"machine-{unit}")
            machine = session.get(Machine, machine_id)
            if machine is None:
                machine = Machine(
                    id=machine_id,
                    name=f"Motor {unit:02}",
                    type="motor",
                    line_id=line_id,
                    runtime_hours=100.0 * unit,
                    status="running",
                )
                session.add(machine)
                session.flush()
                session.add_all(
                    [
                        Inventory(
                            machine_id=machine_id,
                            part_id="BRG-6205",
                            quantity=unit,
                            location=f"Rack {group + 1}",
                            reorder_level=2,
                        ),
                        MaintenanceLog(
                            machine_id=machine_id,
                            event_type="inspection",
                            notes="Initial bearing inspection",
                            technician="Demo operator",
                            created_at=now,
                        ),
                        EnergyReading(
                            machine_id=machine_id, ts=now, kwh=4.5 + unit / 10
                        ),
                    ]
                )
            plan_id = seed_id(f"maintenance-plan-{unit}")
            if session.get(MaintenancePlan, plan_id) is None:
                session.add(
                    MaintenancePlan(
                        id=plan_id,
                        machine_id=machine_id,
                        event_type="inspection",
                        scheduled_at=now + timedelta(days=unit),
                    )
                )
            last = session.scalar(
                select(SensorReading)
                .where(SensorReading.machine_id == machine_id)
                .order_by(SensorReading.ts.desc())
                .limit(1)
            )
            cycle = last.cycle + 1 if last else 1
            timestamp = last.ts + timedelta(hours=1) if last else now
            values = sensor_values(unit, cycle)
            if unit == spike_unit or (
                spike_unit is None and cycle % 50 == 0 and unit == 1
            ):
                inject_anomaly(values)
            machine.runtime_hours += 1
            session.add(
                SensorReading(
                    machine_id=machine_id, cycle=cycle, ts=timestamp, sensors=values
                )
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate one hour of simulated factory readings"
    )
    parser.add_argument("--spike-unit", type=int, choices=range(1, 7))
    args = parser.parse_args()
    load_dotenv()
    with Session(create_engine(os.environ["DATABASE_URL"])) as session, session.begin():
        generate_cycle(session, args.spike_unit)
    print("Saved one cycle for six machines.")


if __name__ == "__main__":
    main()
