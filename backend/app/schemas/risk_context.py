from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RiskContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(min_length=1)
    district: str = Field(min_length=1)
    crop: str = Field(min_length=1)
    crop_year: int = Field(gt=0)
    season: str = Field(min_length=1)
    area: float = Field(gt=0, allow_inf_nan=False)


class APYHistoricalRecord(BaseModel):
    crop_year: int
    production: float | None
    yield_value: float | None
    area: float | None


class APYContext(BaseModel):
    data_label: Literal["Historical APY data"] = "Historical APY data"
    available: bool
    matched: bool
    record_count: int = Field(ge=0)
    available_years: list[int]
    historical_records: list[APYHistoricalRecord]
    historical_production_values: list[float | None]
    historical_yield_values: list[float | None]
    historical_area_values: list[float | None]
    average_production: float | None
    average_yield: float | None
    average_area: float | None
    latest_year: int | None
    latest_production: float | None
    latest_production_year: int | None
    latest_yield: float | None
    latest_yield_year: int | None
    latest_area: float | None
    message: str | None = None


class MLProductionContext(BaseModel):
    prediction_available: bool
    predicted_production: float | None
    model_name: str | None
    feature_inputs: dict[str, str | int | float]
    reason: str | None = None


class AgriculturalRiskContext(BaseModel):
    apy_context: APYContext
    ml_context: MLProductionContext
    data_disclaimer: list[str]