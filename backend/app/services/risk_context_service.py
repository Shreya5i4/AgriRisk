import json
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.ml.predictor import Predictor
from app.schemas.risk_context import (
    AgriculturalRiskContext,
    APYContext,
    MLProductionContext,
    RiskContextRequest,
)
from app.services.apy_context_service import APYContextService


DATA_DISCLAIMER = [
    "APY values are historical agricultural data.",
    "Historical APY data is not official insurance data.",
    "APY area is not assumed to be insured area.",
    "APY yield is not assumed to be official PMFBY Actual Yield.",
    "ML prediction is production context, not an insurance claim prediction.",
]


@lru_cache(maxsize=1)
def _load_model_name(artifact_path: str) -> str | None:
    metadata_path = Path(artifact_path).with_name(f"{Path(artifact_path).stem}.metadata.json")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    model_name = metadata.get("model_type")
    return model_name if isinstance(model_name, str) else None


class AgriculturalRiskContextService:
    def __init__(
        self,
        *,
        apy_service: APYContextService | None = None,
        predictor: Predictor | None = None,
    ) -> None:
        self.apy_service = apy_service or APYContextService()
        self.predictor = predictor or Predictor()

    def get_context(self, request: RiskContextRequest) -> AgriculturalRiskContext:
        try:
            apy_context = self.apy_service.get_history(request)
        except Exception:
            apy_context = self.apy_service._empty_context(
                available=False,
                message="Historical APY data is temporarily unavailable.",
            )

        feature_inputs: dict[str, str | int | float] = {
            "State": request.state,
            "District": request.district,
            "Crop": request.crop,
            "Crop_Year": request.crop_year,
            "Season": request.season,
            "Area": request.area,
        }
        ml_context = self._get_ml_context(feature_inputs)

        return AgriculturalRiskContext(
            apy_context=apy_context,
            ml_context=ml_context,
            data_disclaimer=DATA_DISCLAIMER.copy(),
        )

    def _get_ml_context(
        self, feature_inputs: dict[str, str | int | float]
    ) -> MLProductionContext:
        try:
            unsupported = self.predictor.unsupported_categories(feature_inputs)
            if unsupported:
                return MLProductionContext(
                    prediction_available=False,
                    predicted_production=None,
                    model_name=_load_model_name(str(get_settings().model_artifact_path)),
                    feature_inputs=feature_inputs,
                    reason=(
                        "Input category is not supported by the trained model: "
                        + ", ".join(unsupported)
                        + "."
                    ),
                )

            prediction = self.predictor.predict(feature_inputs)
            return MLProductionContext(
                prediction_available=True,
                predicted_production=float(prediction["prediction"]),
                model_name=_load_model_name(str(get_settings().model_artifact_path)),
                feature_inputs=feature_inputs,
                reason=None,
            )
        except Exception:
            return MLProductionContext(
                prediction_available=False,
                predicted_production=None,
                model_name=_load_model_name(str(get_settings().model_artifact_path)),
                feature_inputs=feature_inputs,
                reason="Production prediction is unavailable for the selected inputs.",
            )