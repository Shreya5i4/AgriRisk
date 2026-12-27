from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.core.config import get_settings
from app.services.errors import AppServiceError


@lru_cache(maxsize=4)
def _load_artifact(path: str) -> dict[str, Any]:
    artifact_path = Path(path)
    if not artifact_path.is_file():
        raise AppServiceError(
            "No trained model is available. Train and validate a model before requesting predictions.",
            code="model_unavailable",
        )
    try:
        artifact = joblib.load(artifact_path)
    except Exception as exc:
        raise AppServiceError("The configured model artifact could not be loaded.", code="model_invalid") from exc
    required = {"pipeline", "feature_columns", "target_column"}
    if not isinstance(artifact, dict) or not required.issubset(artifact):
        raise AppServiceError("The configured model artifact has an unsupported format.", code="model_invalid")
    return artifact


class Predictor:
    def unsupported_categories(self, features: dict[str, str | int | float]) -> list[str]:
        artifact = _load_artifact(str(get_settings().model_artifact_path))
        preprocessing = artifact["pipeline"].named_steps["preprocess"]

        for transformer_name, transformer, columns in preprocessing.transformers_:
            if transformer_name != "categorical":
                continue
            encoder = transformer.named_steps["encode"]
            unsupported = [
                column
                for column, categories in zip(columns, encoder.categories_)
                if column in {"State", "District", "Crop", "Season"}
                and (column not in features or features[column] not in categories)
            ]
            return unsupported
        return []

    def predict(self, features: dict[str, str | int | float]) -> dict[str, Any]:
        artifact = _load_artifact(str(get_settings().model_artifact_path))
        feature_columns = artifact["feature_columns"]
        missing = set(feature_columns) - set(features)
        if missing:
            raise AppServiceError(
                f"Missing model features: {', '.join(sorted(missing))}",
                code="missing_features",
                status_code=422,
            )

        input_frame = pd.DataFrame([{column: features[column] for column in feature_columns}])
        try:
            prediction = float(artifact["pipeline"].predict(input_frame)[0])
        except (TypeError, ValueError) as exc:
            raise AppServiceError("The supplied feature values are not valid for this model.", code="invalid_features", status_code=422) from exc
        return {"prediction": prediction, "target": artifact["target_column"]}