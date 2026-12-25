"""Idempotent loader for held-out Elo evaluation and calibration data."""

import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db import engine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def clean_value(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def read_csv_records(path):
    df = pd.read_csv(path)
    for column in ["kickoff_utc"]:
        if column in df.columns:
            df[column] = pd.to_datetime(
                df[column], errors="raise", utc=True
            )
    return [
        {key: clean_value(value) for key, value in row.items()}
        for row in df.to_dict(orient="records")
    ]


def upsert_records(table_name, records, key_cols, bind):
    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=bind)
    update_cols = [
        col.name for col in table.columns
        if col.name not in key_cols
    ]
    statement = pg_insert(table).values(records)
    if update_cols:
        statement = statement.on_conflict_do_update(
            index_elements=key_cols,
            set_={
                col: getattr(statement.excluded, col)
                for col in update_cols
            },
        )
    else:
        statement = statement.on_conflict_do_nothing(
            index_elements=key_cols
        )
    bind.execute(statement)
    return len(records)


def load_model_evaluation(processed_dir=PROCESSED_DIR):
    predictions = read_csv_records(
        Path(processed_dir) / "elo_test_predictions.csv"
    )
    calibration = read_csv_records(
        Path(processed_dir) / "elo_calibration_summary.csv"
    )

    calibration_records = [
        {
            "model": row["model"],
            "outcome_class": row["outcome_class"],
            "bin_lower": float(row["bin_lower"]),
            "bin_upper": float(row["bin_upper"]),
            "observation_count": int(row["count"]),
            "mean_predicted_probability": float(
                row["mean_predicted_probability"]
            ),
            "observed_frequency": float(row["observed_frequency"]),
        }
        for row in calibration
    ]

    with engine.begin() as connection:
        run_id = connection.execute(
            text("""
                INSERT INTO etl_run_log (pipeline_step, status)
                VALUES ('model_evaluation_load', 'RUNNING')
                RETURNING run_id
            """)
        ).scalar_one()

        try:
            n_pred = upsert_records(
                "model_prediction_eval",
                predictions,
                ["match_id"],
                connection,
            )
            n_cal = upsert_records(
                "model_calibration",
                calibration_records,
                ["model", "outcome_class", "bin_lower", "bin_upper"],
                connection,
            )
            connection.execute(
                text("""
                    UPDATE etl_run_log
                    SET status = 'SUCCESS',
                        finished_at = now(),
                        rows_extracted = :extracted,
                        rows_loaded = :loaded
                    WHERE run_id = :run_id
                """),
                {
                    "extracted": len(predictions) + len(calibration_records),
                    "loaded": n_pred + n_cal,
                    "run_id": run_id,
                },
            )
        except Exception as exc:
            connection.execute(
                text("""
                    UPDATE etl_run_log
                    SET status = 'FAILED',
                        finished_at = now(),
                        error_message = :error
                    WHERE run_id = :run_id
                """),
                {"error": str(exc), "run_id": run_id},
            )
            raise

    return {"predictions": n_pred, "calibration": n_cal}


def main():
    parser = argparse.ArgumentParser(
        description="Load Elo evaluation and calibration tables."
    )
    parser.add_argument(
        "--processed-dir",
        default=str(PROCESSED_DIR),
        help="Directory containing the evaluated model CSV files.",
    )
    args = parser.parse_args()
    counts = load_model_evaluation(Path(args.processed_dir))
    print("Model evaluation loaded:", counts)


if __name__ == "__main__":
    main()
