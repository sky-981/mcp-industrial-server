import asyncio
import os
import sys
from math import isfinite

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError

from data_generator.generate import seed_id
from server.core.config import get_database_url
from server.tools import predict_failure_risk as risk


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


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_missing_model_leaves_other_tools_available(tmp_path):
    async def check():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "server.main"],
            env={
                "DATABASE_URL": get_database_url(),
                "RUL_MODEL_DIR": str(tmp_path / "missing_model"),
                "RUL_PIPELINE_PATH": str(tmp_path / "missing_pipeline"),
            },
        )
        async with Client(transport, timeout=10) as client:
            args = {"machine_id": str(seed_id("machine-1"))}
            with pytest.raises(ToolError, match="^risk_unavailable:"):
                await client.call_tool("predict_failure_risk", args)
            result = await client.call_tool("machine_status", args)
            assert result.structured_content["machine_id"] == args["machine_id"]
            assert await client.ping()

    asyncio.run(check())


@pytest.mark.skipif(
    os.getenv("TEST_MACHINE_STATUS_DB") != "1", reason="requires seeded PostgreSQL"
)
def test_inference_error_returns_unavailable(monkeypatch):
    class BrokenModel:
        minimum_cycles = 1

        def explain_latest(self, readings):
            raise RuntimeError("internal model error")

    monkeypatch.setattr(risk, "_get_model", BrokenModel)
    with pytest.raises(ToolError, match="^risk_unavailable: RUL prediction failed$"):
        risk.predict_failure_risk(seed_id("machine-1"))
