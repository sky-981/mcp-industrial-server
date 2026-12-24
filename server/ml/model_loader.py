from collections.abc import Mapping, Sequence
from math import isfinite
from pathlib import Path
from typing import Any


class RulModel:
    def __init__(self, pipeline: Any, model: Any) -> None:
        self._pipeline = pipeline
        self._model = model
        config = pipeline.config
        if config is None:
            raise ValueError("Feature pipeline must be fitted")
        self.minimum_cycles = max(
            max(config.lags) + 1, max(config.rolling_windows), config.slope_window
        )

    def _latest_features(self, readings: Sequence[Mapping[str, int | float]]) -> Any:
        import pandas as pd  # type: ignore[import-not-found,import-untyped]

        if len(readings) < self.minimum_cycles:
            raise ValueError(f"At least {self.minimum_cycles} readings are required")
        frame = pd.DataFrame(readings)
        if "unit_id" not in frame or frame["unit_id"].nunique(dropna=False) != 1:
            raise ValueError("Readings must belong to one unit")
        if frame["unit_id"].isna().any() or "cycle" not in frame:
            raise ValueError("Readings must include unit_id and cycle")
        cycles = sorted(frame["cycle"])
        if any(
            not isfinite(cycle) or cycle < 1 or cycle % 1 for cycle in cycles
        ) or any(b != a + 1 for a, b in zip(cycles, cycles[1:])):
            raise ValueError("Readings must have consecutive positive cycles")

        features = self._pipeline.transform(frame).drop(columns="unit_id")
        if list(features.columns) != list(self._model.feature_name_):
            raise ValueError("Feature pipeline output does not match the saved model")
        return features.tail(1)

    def predict_latest(self, readings: Sequence[Mapping[str, int | float]]) -> float:
        return self._predict(self._latest_features(readings))

    def _predict(self, features: Any) -> float:
        prediction = float(self._model.predict(features)[0])
        if not isfinite(prediction):
            raise ValueError("Model returned a nonfinite RUL estimate")
        return prediction

    def explain_latest(
        self, readings: Sequence[Mapping[str, int | float]]
    ) -> tuple[float, list[tuple[str, float]]]:
        features = self._latest_features(readings)
        prediction = self._predict(features)
        contributions = self._model.predict(features, pred_contrib=True)[0]
        sensors: dict[str, float] = {}
        # The last contribution is the model baseline, not a sensor effect.
        for feature, contribution in zip(
            features.columns, contributions[:-1], strict=True
        ):
            if feature.startswith("sensor_"):
                sensor = "_".join(feature.split("_", 2)[:2])
                sensors[sensor] = sensors.get(sensor, 0.0) + float(contribution)
        ranked = sorted(sensors.items(), key=lambda item: abs(item[1]), reverse=True)
        return prediction, ranked[:3]


def load_rul_model(model_dir: Path, pipeline_path: Path) -> RulModel:
    """Load a trusted Project 01 LightGBM artifact and its feature pipeline."""
    if not (model_dir / "MLmodel").is_file():
        raise FileNotFoundError("LightGBM artifact directory must contain MLmodel")
    if not pipeline_path.is_file():
        raise FileNotFoundError("Feature pipeline file not found")

    import joblib  # type: ignore[import-not-found,import-untyped]
    from mlflow import lightgbm  # type: ignore[import-not-found,import-untyped]

    return RulModel(joblib.load(pipeline_path), lightgbm.load_model(str(model_dir)))
