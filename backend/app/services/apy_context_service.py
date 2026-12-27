from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from app.core.config import get_settings
from app.ml.preprocessing import load_apy_data
from app.schemas.risk_context import APYContext, APYHistoricalRecord, RiskContextRequest


@lru_cache(maxsize=1)
def _load_cached_apy_data(dataset_path: str) -> pd.DataFrame:
    return load_apy_data(Path(dataset_path))


class APYContextService:
    def __init__(self) -> None:
        self.dataset_path = str(get_settings().apy_dataset_path.resolve())

    def get_history(self, request: RiskContextRequest) -> APYContext:
        frame = _load_cached_apy_data(self.dataset_path)
        crop_years = pd.to_numeric(frame["Crop_Year"], errors="coerce")
        selected = (
            frame["State"].eq(request.state)
            & frame["District"].eq(request.district)
            & frame["Crop"].eq(request.crop)
            & frame["Season"].eq(request.season)
            & crop_years.le(request.crop_year)
        )
        matching = frame.loc[selected].copy()
        matching["_crop_year"] = crop_years.loc[selected].astype(int)
        for column in ("Production", "Yield", "Area"):
            values = pd.to_numeric(matching[column], errors="coerce")
            matching[column] = values.where(np.isfinite(values), np.nan)

        if matching.empty:
            return self._empty_context(
                available=True,
                message="No historical APY records matched this exact location, crop, season, and year.",
            )

        matching = matching.sort_values("_crop_year", kind="stable")
        years = matching["_crop_year"].astype(int).tolist()
        production = matching["Production"].tolist()
        yields = matching["Yield"].tolist()
        areas = matching["Area"].tolist()

        records = [
            APYHistoricalRecord(
                crop_year=int(row["_crop_year"]),
                production=self._optional_float(row["Production"]),
                yield_value=self._optional_float(row["Yield"]),
                area=self._optional_float(row["Area"]),
            )
            for _, row in matching.iterrows()
        ]

        latest_production, latest_production_year = self._latest_available(matching, "Production")
        latest_yield, latest_yield_year = self._latest_available(matching, "Yield")
        latest_area, _ = self._latest_available(matching, "Area")
        latest_row = matching.iloc[-1]

        return APYContext(
            available=True,
            matched=True,
            record_count=len(matching),
            available_years=sorted(set(years)),
            historical_records=records,
            historical_production_values=[self._optional_float(value) for value in production],
            historical_yield_values=[self._optional_float(value) for value in yields],
            historical_area_values=[self._optional_float(value) for value in areas],
            average_production=self._average(matching["Production"]),
            average_yield=self._average(matching["Yield"]),
            average_area=self._average(matching["Area"]),
            latest_year=int(latest_row["_crop_year"]),
            latest_production=latest_production,
            latest_production_year=latest_production_year,
            latest_yield=latest_yield,
            latest_yield_year=latest_yield_year,
            latest_area=latest_area,
            message=None,
        )

    @staticmethod
    def _empty_context(*, available: bool, message: str) -> APYContext:
        return APYContext(
            available=available,
            matched=False,
            record_count=0,
            available_years=[],
            historical_records=[],
            historical_production_values=[],
            historical_yield_values=[],
            historical_area_values=[],
            average_production=None,
            average_yield=None,
            average_area=None,
            latest_year=None,
            latest_production=None,
            latest_production_year=None,
            latest_yield=None,
            latest_yield_year=None,
            latest_area=None,
            message=message,
        )

    @staticmethod
    def _optional_float(value: object) -> float | None:
        if pd.isna(value):
            return None
        result = float(value)
        return result if np.isfinite(result) else None

    @classmethod
    def _average(cls, values: pd.Series) -> float | None:
        available = values.dropna()
        if available.empty:
            return None
        return cls._optional_float(available.mean())

    @classmethod
    def _latest_available(cls, frame: pd.DataFrame, column: str) -> tuple[float | None, int | None]:
        available = frame.loc[frame[column].notna(), ["_crop_year", column]]
        if available.empty:
            return None, None
        latest = available.iloc[-1]
        return cls._optional_float(latest[column]), int(latest["_crop_year"])