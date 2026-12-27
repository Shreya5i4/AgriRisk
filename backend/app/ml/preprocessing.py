from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.core.config import get_settings

DEFAULT_TARGET = "Production"
PRODUCTION_FEATURE_CANDIDATES = [
    "State",
    "District",
    "Crop",
    "Crop_Year",
    "Season",
    "Area",
]
YIELD_FEATURE_CANDIDATES = ["State", "District", "Crop", "Crop_Year", "Season"]
GEOGRAPHY_CROP_GROUP = ["State", "District", "Crop"]
KNOWN_TARGET_LEAKAGE = {
    # Observed APY values confirm Yield is usually Production / Area, rounded to 2 decimals.
    "Production": {"Yield"},
    "Yield": {"Production", "Area"},
}


def clean_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    cleaned = dataframe.copy()
    cleaned.columns = [str(column).strip() for column in cleaned.columns]
    if cleaned.columns.duplicated().any():
        duplicates = cleaned.columns[cleaned.columns.duplicated()].tolist()
        raise ValueError(f"Column names are duplicated after trimming whitespace: {duplicates}")

    # The source has whitespace in headers and category values; blank text becomes missing.
    for column in cleaned.select_dtypes(include=["object", "string"]).columns:
        values = cleaned[column].astype("string").str.strip()
        values = values.mask(values.eq(""), pd.NA)
        cleaned[column] = values.astype(object).where(values.notna(), np.nan)
    return cleaned


def load_apy_data(path: str | Path | None = None) -> pd.DataFrame:
    dataset_path = Path(path) if path is not None else get_settings().apy_dataset_path
    if not dataset_path.is_file():
        raise FileNotFoundError(f"APY dataset not found: {dataset_path}")

    return clean_dataframe(pd.read_csv(dataset_path))


def _yield_ratio_diagnostic(dataframe: pd.DataFrame) -> dict[str, int | float | None]:
    required = {"Area", "Production", "Yield"}
    if not required.issubset(dataframe.columns):
        return {"comparable_rows": 0, "rounded_ratio_matches": 0, "match_rate": None}

    area = pd.to_numeric(dataframe["Area"], errors="coerce")
    production = pd.to_numeric(dataframe["Production"], errors="coerce")
    yield_values = pd.to_numeric(dataframe["Yield"], errors="coerce")
    valid = area.notna() & production.notna() & yield_values.notna() & area.ne(0)
    comparable_rows = int(valid.sum())
    if comparable_rows == 0:
        return {"comparable_rows": 0, "rounded_ratio_matches": 0, "match_rate": None}

    matches = np.isclose(
        np.round(production.loc[valid] / area.loc[valid], 2),
        yield_values.loc[valid],
        rtol=0,
        atol=1e-8,
    )
    match_count = int(matches.sum())
    return {
        "comparable_rows": comparable_rows,
        "rounded_ratio_matches": match_count,
        "match_rate": match_count / comparable_rows,
    }


def analyze_dataset(dataframe: pd.DataFrame) -> dict[str, Any]:
    frame = clean_dataframe(dataframe)
    categorical_columns = frame.select_dtypes(include=["object", "string", "category"]).columns
    numeric_columns = frame.select_dtypes(include=["number"]).columns

    unique_values = {
        column: sorted(frame[column].dropna().astype(str).unique().tolist())
        for column in categorical_columns
    }
    production_feature_candidates = [
        column
        for column in PRODUCTION_FEATURE_CANDIDATES
        if column in frame.columns and column not in KNOWN_TARGET_LEAKAGE[DEFAULT_TARGET]
    ]
    yield_feature_candidates = [column for column in YIELD_FEATURE_CANDIDATES if column in frame.columns]
    target_candidates = [column for column in ["Production", "Yield"] if column in numeric_columns]
    ratio_diagnostic = _yield_ratio_diagnostic(frame)
    if ratio_diagnostic["match_rate"] is not None:
        yield_note = (
            f"Yield matches rounded Production / Area in "
            f"{ratio_diagnostic['rounded_ratio_matches']} of {ratio_diagnostic['comparable_rows']} "
            "comparable rows; exclude it when predicting Production to avoid target leakage."
        )
    else:
        yield_note = "The Production / Area relationship could not be checked from the available values."

    return {
        "row_count": int(frame.shape[0]),
        "column_count": int(frame.shape[1]),
        "column_names": frame.columns.tolist(),
        "data_types": {column: str(dtype) for column, dtype in frame.dtypes.items()},
        "missing_values": frame.isna().sum().astype(int).to_dict(),
        "duplicate_records": int(frame.duplicated().sum()),
        "categorical_unique_values": unique_values,
        "basic_statistics": frame.describe(include="all").transpose(),
        "potential_input_features_by_target": {
            "Production": production_feature_candidates,
            "Yield": yield_feature_candidates,
        },
        "numeric_target_candidates": target_candidates,
        "yield_relationship": ratio_diagnostic,
        "suitability": {
            "production_prediction": (
                "Suitable for an exploratory supervised baseline: Production is present as a numeric "
                "target, but rows missing Production must be omitted from training."
                if "Production" in frame.columns
                else "Not suitable: Production target is absent."
            ),
            "yield_analysis": (
                "Suitable for descriptive analysis: Yield is present as a numeric measurement. "
                "Inspect extreme values and units before interpretation."
                if "Yield" in frame.columns
                else "Not suitable: Yield measurement is absent."
            ),
            "crop_risk_prediction": (
                "Not suitable as a supervised risk target: no explicit loss, claim, damage, or hazard "
                "outcome is present. This dataset alone cannot train a crop-risk predictor."
            ),
            "leakage_check": yield_note,
        },
    }


def print_analysis_report(report: dict[str, Any]) -> None:
    print(f"Rows: {report['row_count']:,}")
    print(f"Columns: {report['column_count']}")
    print(f"Column names: {report['column_names']}")
    print("\nData types:")
    print(pd.Series(report["data_types"], name="dtype").to_string())
    print("\nMissing values:")
    print(pd.Series(report["missing_values"], name="count").to_string())
    print(f"\nExact duplicate records: {report['duplicate_records']:,}")
    print("\nUnique categorical values:")
    for column, values in report["categorical_unique_values"].items():
        print(f"{column} ({len(values)}): {values}")
    print("\nBasic statistics:")
    print(report["basic_statistics"].to_string())
    print("\nPotential input features by target:")
    for target, features in report["potential_input_features_by_target"].items():
        print(f"{target}: {features}")
    print("Numeric target candidates:")
    print(report["numeric_target_candidates"])
    print("\nSuitability:")
    for topic, assessment in report["suitability"].items():
        print(f"- {topic}: {assessment}")


def make_preprocessor(features: pd.DataFrame) -> ColumnTransformer:
    numeric_columns = features.select_dtypes(include=["number"]).columns.tolist()
    categorical_columns = [column for column in features.columns if column not in numeric_columns]
    transformers: list[tuple[str, Pipeline, list[str]]] = []

    if numeric_columns:
        transformers.append(
            ("numeric", Pipeline([("impute", SimpleImputer(strategy="median"))]), numeric_columns)
        )
    if categorical_columns:
        transformers.append(
            (
                "categorical",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="most_frequent")),
                        ("encode", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_columns,
            )
        )
    if not transformers:
        raise ValueError("At least one feature column is required")
    return ColumnTransformer(transformers, remainder="drop")


def prepare_train_test(
    dataframe: pd.DataFrame,
    *,
    target_column: str = DEFAULT_TARGET,
    feature_columns: list[str] | None = None,
    test_size: float = 0.2,
    random_state: int = 42,
) -> dict[str, Any]:
    frame = clean_dataframe(dataframe)
    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1")
    if target_column not in frame.columns:
        raise ValueError(f"Target column does not exist: {target_column}")

    if feature_columns is None:
        if target_column == "Production":
            feature_columns = [column for column in PRODUCTION_FEATURE_CANDIDATES if column in frame.columns]
        else:
            raise ValueError("Specify feature_columns explicitly for non-default targets")
    if not feature_columns:
        raise ValueError("At least one feature column is required")
    missing_columns = (set(feature_columns) | {target_column}) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Requested columns do not exist: {', '.join(sorted(missing_columns))}")
    if target_column in feature_columns:
        raise ValueError("The target column cannot also be an input feature")
    leaked = KNOWN_TARGET_LEAKAGE.get(target_column, set()).intersection(feature_columns)
    if leaked:
        raise ValueError(
            f"Potentially leaking features for {target_column}: {', '.join(sorted(leaked))}"
        )

    numeric_target = pd.to_numeric(frame[target_column], errors="coerce")
    valid_target = numeric_target.notna() & np.isfinite(numeric_target)
    valid_frame = frame.loc[valid_target].copy()
    features = valid_frame[feature_columns]
    target = numeric_target.loc[valid_target].astype(float)
    if len(features) < 2:
        raise ValueError("At least two rows with a numeric target are required")

    groups_available = [column for column in GEOGRAPHY_CROP_GROUP if column in frame.columns]
    if groups_available:
        # Keep repeated records for the same state/district/crop together across the split.
        groups = (
            valid_frame[groups_available]
            .astype("string")
            .fillna("<missing>")
            .agg("\x1f".join, axis=1)
        )
        if groups.nunique() > 1:
            splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
            train_indices, test_indices = next(splitter.split(features, target, groups=groups))
        else:
            raise ValueError("At least two distinct geography/crop groups are required for a leakage-aware split")
    else:
        raise ValueError(
            f"Cannot group the split: dataset lacks geography/crop columns {GEOGRAPHY_CROP_GROUP}"
        )

    return {
        "X_train": features.iloc[train_indices].copy(),
        "X_test": features.iloc[test_indices].copy(),
        "y_train": target.iloc[train_indices].copy(),
        "y_test": target.iloc[test_indices].copy(),
        "feature_columns": list(feature_columns),
        "target_column": target_column,
        "dropped_missing_target_rows": int((~valid_target).sum()),
        "group_columns": groups_available,
        "random_state": random_state,
    }