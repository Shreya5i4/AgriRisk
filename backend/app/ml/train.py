import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.core.config import get_settings
from app.ml.preprocessing import (
    DEFAULT_TARGET,
    analyze_dataset,
    load_apy_data,
    make_preprocessor,
    prepare_train_test,
    print_analysis_report,
)


def train_production_model(
    dataframe: pd.DataFrame | None = None,
    *,
    artifact_path: str | Path | None = None,
    test_size: float = 0.2,
    random_state: int = 42,
) -> dict[str, Any]:
    """Fit and evaluate a reproducible APY Production baseline model.

    This is a production-regression experiment, not an insurance-risk model. Yield is
    deliberately excluded because its observed values usually equal Production / Area.
    """
    frame = dataframe if dataframe is not None else load_apy_data()
    settings = get_settings()
    destination = Path(artifact_path) if artifact_path else settings.model_artifact_path
    metadata_path = destination.with_name(f"{destination.stem}.metadata.json")
    splits = prepare_train_test(
        frame,
        target_column=DEFAULT_TARGET,
        test_size=test_size,
        random_state=random_state,
    )
    model = Pipeline(
        [
            ("preprocess", make_preprocessor(splits["X_train"])),
            (
                "regressor",
                RandomForestRegressor(
                    n_estimators=100,
                    max_depth=20,
                    min_samples_leaf=2,
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    model.fit(splits["X_train"], splits["y_train"])
    predictions = model.predict(splits["X_test"])
    metrics = {
        "mae": float(mean_absolute_error(splits["y_test"], predictions)),
        "rmse": float(np.sqrt(mean_squared_error(splits["y_test"], predictions))),
        "r2": float(r2_score(splits["y_test"], predictions)),
    }
    metadata = {
        "dataset_path": str(settings.apy_dataset_path) if dataframe is None else None,
        "dataset_rows": int(frame.shape[0]),
        "dataset_columns": int(frame.shape[1]),
        "feature_columns": splits["feature_columns"],
        "target": splits["target_column"],
        "model_type": type(model.named_steps["regressor"]).__name__,
        "training_rows": len(splits["y_train"]),
        "test_rows": len(splits["y_test"]),
        "test_size": test_size,
        "split_strategy": "GroupShuffleSplit",
        "split_group_columns": splits["group_columns"],
        "dropped_missing_target_rows": splits["dropped_missing_target_rows"],
        "random_state": random_state,
        "metrics": metrics,
    }

    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "pipeline": model,
            "feature_columns": splits["feature_columns"],
            "target_column": splits["target_column"],
            "model_type": metadata["model_type"],
            "training_rows": metadata["training_rows"],
            "test_rows": metadata["test_rows"],
            "metrics": metrics,
            "random_state": random_state,
            "split_group_columns": splits["group_columns"],
        },
        destination,
    )
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return {
        "artifact_path": str(destination),
        "metadata_path": str(metadata_path),
        "target_column": splits["target_column"],
        "feature_columns": splits["feature_columns"],
        "dropped_missing_target_rows": splits["dropped_missing_target_rows"],
        "train_rows": len(splits["y_train"]),
        "test_rows": len(splits["y_test"]),
        "split_group_columns": splits["group_columns"],
        "random_state": random_state,
        **metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit APY data and train a Production baseline.")
    parser.add_argument(
        "--analyze-only",
        action="store_true",
        help="Print the dataset audit without fitting a model or writing an artifact.",
    )
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--artifact", type=Path, help="Override the configured model artifact path.")
    args = parser.parse_args()

    try:
        dataframe = load_apy_data()
        print_analysis_report(analyze_dataset(dataframe))
        if args.analyze_only:
            return
        result = train_production_model(
            dataframe,
            artifact_path=args.artifact,
            test_size=args.test_size,
            random_state=args.random_state,
        )
    except (FileNotFoundError, ValueError) as exc:
        parser.exit(status=2, message=f"Analysis/training stopped: {exc}\n")

    print("\nTraining results:")
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()