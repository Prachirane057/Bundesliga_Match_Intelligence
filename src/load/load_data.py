from pathlib import Path

import pandas as pd
from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db import engine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

LOAD_CONFIG = [
    ("leagues.csv", "dim_league", ["league_shortcut"]),
    ("teams.csv", "dim_team", ["team_id"]),
    ("venues.csv", "dim_venue", ["venue_id"]),
    ("matches.csv", "fact_match", ["match_id"]),
    ("goals.csv", "fact_goal", ["goal_id"]),
    ("rejected_goals.csv", "rejected_goal", ["goal_id"]),
]


def clean_value(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def prepare_dataframe(file_path):
    df = pd.read_csv(file_path)

    for column in ["kickoff_utc", "last_update_utc"]:
        if column in df.columns:
            parsed = pd.to_datetime(df[column], errors="coerce", utc=True)
            df[column] = parsed.dt.tz_convert(None)

    return [
        {key: clean_value(value) for key, value in row.items()}
        for row in df.to_dict(orient="records")
    ]


def ensure_extra_tables_and_columns(connection):
    connection.execute(text("""
        ALTER TABLE fact_goal
        ADD COLUMN IF NOT EXISTS scoring_team_id INTEGER
    """))
    connection.execute(text("""
        ALTER TABLE fact_goal
        ADD COLUMN IF NOT EXISTS comment TEXT
    """))
    connection.execute(text("""
        CREATE TABLE IF NOT EXISTS rejected_goal (
            goal_id INTEGER PRIMARY KEY,
            source_file VARCHAR(150) NOT NULL,
            match_id INTEGER,
            reason TEXT NOT NULL,
            raw_goal TEXT
        )
    """))


def load_table(connection, csv_name, table_name, conflict_keys, metrics):
    file_path = PROCESSED_DIR / csv_name

    if not file_path.exists():
        raise FileNotFoundError(f"Processed CSV not found: {file_path}")

    records = prepare_dataframe(file_path)
    metrics["rows_extracted"] += len(records)

    if not records:
        print(f"SKIPPED: {table_name} has no records.")
        return 0

    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=connection)

    table_columns = set(table.columns.keys())
    csv_columns = set(records[0].keys())
    unknown_columns = csv_columns - table_columns

    if unknown_columns:
        raise ValueError(
            f"{table_name}: unknown database columns: {sorted(unknown_columns)}"
        )

    for key in conflict_keys:
        if key not in table_columns:
            raise ValueError(f"Conflict key {key} missing from {table_name}")

    loaded = 0

    for start in range(0, len(records), 500):
        batch = records[start:start + 500]
        statement = pg_insert(table).values(batch)

        update_columns = {
            column.name: statement.excluded[column.name]
            for column in table.columns
            if column.name not in conflict_keys and not column.primary_key
        }

        if update_columns:
            statement = statement.on_conflict_do_update(
                index_elements=conflict_keys,
                set_=update_columns
            )
        else:
            statement = statement.on_conflict_do_nothing(
                index_elements=conflict_keys
            )

        connection.execute(statement)
        loaded += len(batch)

    print(f"LOADED: {table_name}: {loaded:,} rows")
    return loaded


def create_etl_run():
    with engine.begin() as connection:
        run_id = connection.execute(text("""
            INSERT INTO etl_run_log (pipeline_step, status)
            VALUES ('postgresql_load', 'RUNNING')
            RETURNING run_id
        """)).scalar_one()
    return run_id


def finish_etl_run(
    run_id, status, rows_extracted, rows_loaded, error_message=None
):
    with engine.begin() as connection:
        connection.execute(text("""
            UPDATE etl_run_log
            SET finished_at = now(),
                status = :status,
                rows_extracted = :rows_extracted,
                rows_loaded = :rows_loaded,
                error_message = :error_message
            WHERE run_id = :run_id
        """), {
            "run_id": run_id,
            "status": status,
            "rows_extracted": rows_extracted,
            "rows_loaded": rows_loaded,
            "error_message": error_message
        })


def main():
    print("\n========== ETL LOAD STARTED ==========\n")

    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(f"Processed directory not found: {PROCESSED_DIR}")

    run_id = create_etl_run()
    print(f"ETL Run ID: {run_id}")

    metrics = {"rows_extracted": 0}
    total_rows = 0

    try:
        with engine.begin() as connection:
            ensure_extra_tables_and_columns(connection)

            for csv_name, table_name, keys in LOAD_CONFIG:
                total_rows += load_table(
                    connection, csv_name, table_name, keys, metrics
                )

        finish_etl_run(
            run_id, "SUCCESS", metrics["rows_extracted"], total_rows
        )

        print("\n========== ETL LOAD COMPLETED ==========")
        print(f"Run ID: {run_id}")
        print(f"Rows extracted: {metrics['rows_extracted']:,}")
        print(f"Rows loaded: {total_rows:,}")
        print("Status: SUCCESS")

    except Exception as exc:
        error_message = f"{type(exc).__name__}: {exc}"[:4000]

        try:
            finish_etl_run(
                run_id, "FAILED", metrics["rows_extracted"], 0, error_message
            )
            print(f"\nETL RUN FAILED: {error_message}")
            print(f"Failure recorded for run ID: {run_id}")
        except Exception as log_error:
            print(f"Could not update ETL failure log: {log_error}")

        raise


if __name__ == "__main__":
    main()
