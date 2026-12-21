import argparse
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import MetaData, Table, select, text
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

BATCH_SIZE = 500


def clean_value(value):
    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, float) and value.is_integer():
        return int(value)

    return value


def normalize_for_compare(value):
    if value is None:
        return None

    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()

    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    if isinstance(value, date):
        return value

    return value


def prepare_dataframe(file_path):
    df = pd.read_csv(file_path)

    for column in ["kickoff_utc", "last_update_utc"]:
        if column in df.columns:
            df[column] = pd.to_datetime(
                df[column],
                errors="coerce",
                utc=True
            )

    return [
        {key: clean_value(value) for key, value in row.items()}
        for row in df.to_dict(orient="records")
    ]


def normalize_for_compare(value):
    if value is None:
        return None

    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()

    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc).replace(tzinfo=None)

    if isinstance(value, date):
        return value

    return value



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


def records_are_equal(new_record, old_record):
    for column, new_value in new_record.items():
        old_value = old_record.get(column)

        if normalize_for_compare(new_value) != normalize_for_compare(old_value):
            return False

    return True


def upsert_records(connection, table, records, conflict_keys):
    if not records:
        return 0

    statement = pg_insert(table).values(records)

    update_columns = {
        column: statement.excluded[column]
        for column in records[0]
        if column in table.columns
        and column not in conflict_keys
        and not table.columns[column].primary_key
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
    return len(records)


def load_table(connection, csv_name, table_name, conflict_keys, mode, metrics):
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
            f"{table_name}: unknown database columns: "
            f"{sorted(unknown_columns)}"
        )

    if len(conflict_keys) != 1:
        raise ValueError(
            f"{table_name}: incremental comparison currently "
            "requires exactly one conflict key."
        )

    key = conflict_keys[0]

    if key not in table_columns:
        raise ValueError(f"Conflict key {key} missing from {table_name}")

    loaded = 0

    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]

        if mode == "full":
            loaded += upsert_records(
                connection, table, batch, conflict_keys
            )
            continue

        keys = [record[key] for record in batch]

        existing_rows = connection.execute(
            select(table).where(table.c[key].in_(keys))
        ).mappings().all()

        existing_by_key = {
            row[key]: dict(row)
            for row in existing_rows
        }

        changed_records = []

        for record in batch:
            existing = existing_by_key.get(record[key])

            if existing is None:
                changed_records.append(record)
            elif not records_are_equal(record, existing):
                changed_records.append(record)

        loaded += upsert_records(
            connection, table, changed_records, conflict_keys
        )

    if mode == "full":
        print(f"FULL LOAD: {table_name}: {loaded:,} rows")
    else:
        print(
            f"INCREMENTAL: {table_name}: "
            f"{loaded:,} inserted/updated, "
            f"{len(records) - loaded:,} unchanged"
        )

    return loaded


def create_etl_run(mode):
    with engine.begin() as connection:
        run_id = connection.execute(text("""
            INSERT INTO etl_run_log (pipeline_step, status)
            VALUES (:pipeline_step, 'RUNNING')
            RETURNING run_id
        """), {
            "pipeline_step": f"postgresql_load_{mode}"
        }).scalar_one()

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
    parser = argparse.ArgumentParser(
        description="Bundesliga PostgreSQL data loader"
    )

    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="full",
        help="Choose full or change-detection incremental loading."
    )

    args = parser.parse_args()
    mode = args.mode

    print(f"\n========== ETL LOAD STARTED: {mode.upper()} ==========\n")

    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(
            f"Processed directory not found: {PROCESSED_DIR}"
        )

    run_id = create_etl_run(mode)
    print(f"ETL Run ID: {run_id}")

    metrics = {"rows_extracted": 0}
    total_rows = 0

    try:
        with engine.begin() as connection:
            ensure_extra_tables_and_columns(connection)

            for csv_name, table_name, keys in LOAD_CONFIG:
                total_rows += load_table(
                    connection,
                    csv_name,
                    table_name,
                    keys,
                    mode,
                    metrics
                )

        finish_etl_run(
            run_id,
            "SUCCESS",
            metrics["rows_extracted"],
            total_rows
        )

        print("\n========== ETL LOAD COMPLETED ==========")
        print(f"Mode: {mode.upper()}")
        print(f"Run ID: {run_id}")
        print(f"Rows extracted: {metrics['rows_extracted']:,}")
        print(f"Rows inserted/updated: {total_rows:,}")
        print("Status: SUCCESS")

    except Exception as exc:
        error_message = f"{type(exc).__name__}: {exc}"[:4000]

        try:
            finish_etl_run(
                run_id,
                "FAILED",
                metrics["rows_extracted"],
                0,
                error_message
            )
            print(f"\nETL RUN FAILED: {error_message}")
            print(f"Failure recorded for run ID: {run_id}")

        except Exception as log_error:
            print(f"Could not update ETL failure log: {log_error}")

        raise


if __name__ == "__main__":
    main()
