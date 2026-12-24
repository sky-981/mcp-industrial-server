import asyncio
import os
import sys
from math import isfinite

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from data_generator.generate import seed_id
from server.core.config import get_database_url


@pytest.mark.skipif(
    os.getenv("TEST_RUL_DB") != "1",
    reason="requires seeded PostgreSQL and model artifacts",
)
def test_predict_failure_risk_over_stdio():
    async def predict():
        env = {
            key: os.environ[key]
            for key in ("RUL_MODEL_DIR", "RUL_PIPELINE_PATH", "PYTHONPATH")
        }
        env["DATABASE_URL"] = get_database_url()
        transport = StdioTransport(
            command=sys.executable, args=["-m", "server.main"], env=env
        )
        async with Client(transport, timeout=60) as client:
            machine_id = str(seed_id("machine-1"))
            result = await client.call_tool(
                "predict_failure_risk", {"machine_id": machine_id}
            )
            prediction = result.structured_content
            assert prediction is not None and prediction["machine_id"] == machine_id
            assert prediction["cycle"] >= 6
            assert isfinite(prediction["predicted_rul_cycles"])
            sensors = prediction["top_contributing_sensors"]
            assert len(sensors) == 3
            assert all(item["sensor"].startswith("sensor_") for item in sensors)
            assert all(isfinite(item["rul_contribution_cycles"]) for item in sensors)
            print(
                f"Cycle {prediction['cycle']}: {prediction['predicted_rul_cycles']:.2f} cycles remaining"
            )

    asyncio.run(predict())
