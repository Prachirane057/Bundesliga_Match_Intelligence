import argparse
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import MetaData, Table, and_, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db import engine
from src.quality.goal_placeholders import empty_goal_placeholder_sql
from src.quality.goal_placeholder_staging import (
    APPROVED_PLACEHOLDER_IDS,
    validate_goal_placeholder_stage,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

LOAD_CONFIG = [
    ("leagues.csv", "dim_league", ["league_shortcut"]),
    ("teams.csv", "dim_team", ["team_id"]),
    ("venues.csv", "dim_venue", ["venue_id"]),
    ("matches.csv", "fact_match", ["match_id"]),
    ("goals.csv", "fact_goal", ["goal_id"]),
    (
        "standings.csv",
        "table_validation",
        ["league_shortcut", "season_start_year", "team_id"],
    ),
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


def prepare_dataframe(file_path=None, contents=None):
    if contents is not None:
        from io import BytesIO

        df = pd.read_csv(BytesIO(contents))
    else:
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
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    if isinstance(value, date):
        return value

    return value


def records_are_equal(new_record, old_record):
    for column, new_value in new_record.items():
        old_value = old_record.get(column)

        if normalize_for_compare(new_value) != normalize_for_compare(old_value):
            return False

    return True


def record_key_condition(table, record, conflict_keys):
    return and_(*(table.c[key] == record[key] for key in conflict_keys))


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


def read_load_inputs(processed_dir, metrics, load_config=None):
    if load_config is None:
        load_config = LOAD_CONFIG
    load_inputs = {}
    for csv_name, table_name, conflict_keys in load_config:
        file_path = Path(processed_dir) / csv_name
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Processed CSV not found: {file_path}"
            )
        records = prepare_dataframe(file_path)
        metrics["rows_extracted"] += len(records)

        if records:
            missing_keys = [
                key
                for key in conflict_keys
                if any(record.get(key) is None for record in records)
            ]
            if missing_keys:
                raise ValueError(
                    f"{csv_name}: NULL conflict key values: {missing_keys}"
                )
            keys = [
                tuple(record[key] for key in conflict_keys)
                for record in records
            ]
            if len(keys) != len(set(keys)):
                raise ValueError(
                    f"{csv_name}: duplicate conflict keys detected."
                )

        load_inputs[table_name] = records

    return load_inputs


def load_table(
    connection,
    csv_name,
    table_name,
    conflict_keys,
    mode,
    metrics,
    processed_dir=None,
    csv_contents=None,
    records=None,
):
    if processed_dir is None:
        processed_dir = PROCESSED_DIR
    file_path = Path(processed_dir) / csv_name

    if records is None:
        if csv_contents is None:
            if not file_path.exists():
                raise FileNotFoundError(
                    f"Processed CSV not found: {file_path}"
                )
            records = prepare_dataframe(file_path)
        else:
            records = prepare_dataframe(contents=csv_contents)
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

    if not conflict_keys:
        raise ValueError(f"{table_name}: conflict keys are required.")

    missing_keys = [
        key for key in conflict_keys
        if key not in table_columns
    ]
    if missing_keys:
        raise ValueError(
            f"Conflict key(s) missing from {table_name}: {missing_keys}"
        )

    loaded = 0

    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]

        if mode == "full":
            loaded += upsert_records(
                connection, table, batch, conflict_keys
            )
            continue

        existing_by_key = {}
        if len(conflict_keys) == 1:
            key = conflict_keys[0]
            keys = [record[key] for record in batch]
            existing_rows = connection.execute(
                select(table).where(table.c[key].in_(keys))
            ).mappings().all()
            existing_by_key = {
                row[key]: dict(row)
                for row in existing_rows
            }
        else:
            conditions = [
                record_key_condition(table, record, conflict_keys)
                for record in batch
            ]

            existing_rows = connection.execute(
                select(table).where(or_(*conditions))
            ).mappings().all()

            existing_by_key = {
                tuple(row[key] for key in conflict_keys): dict(row)
                for row in existing_rows
            }

        changed_records = []

        for record in batch:
            if len(conflict_keys) == 1:
                existing = existing_by_key.get(record[conflict_keys[0]])
            else:
                existing = existing_by_key.get(
                    tuple(record[key] for key in conflict_keys)
                )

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


def find_empty_goal_placeholders(connection, lock=False):
    lock_clause = "FOR UPDATE OF g" if lock else ""
    result = connection.execute(text(f"""
        SELECT g.goal_id
        FROM fact_goal AS g
        WHERE {empty_goal_placeholder_sql('g')}
        ORDER BY g.goal_id
        {lock_clause}
    """))
    return [int(goal_id) for goal_id in result.scalars().all()]


def print_goal_placeholder_candidates(goal_ids, dry_run):
    action = "DRY RUN" if dry_run else "APPLY"
    print(f"Empty goal placeholder cleanup {action}")
    print(f"Candidate count: {len(goal_ids)}")
    print(
        "Candidate goal IDs: "
        + (", ".join(str(goal_id) for goal_id in goal_ids) or "(none)")
    )


def preview_empty_goal_placeholders(connection):
    goal_ids = find_empty_goal_placeholders(connection)
    print_goal_placeholder_candidates(goal_ids, dry_run=True)
    return goal_ids


def remove_empty_goal_placeholders(connection, expected_goal_ids=None):
    goal_ids = find_empty_goal_placeholders(connection, lock=True)
    print_goal_placeholder_candidates(goal_ids, dry_run=False)

    if (
        expected_goal_ids is not None
        and set(goal_ids) != set(expected_goal_ids)
    ):
        raise RuntimeError(
            "Placeholder cleanup aborted: selected goal IDs differ from "
            f"the approved set. Selected: {goal_ids}"
        )

    if not goal_ids:
        return []

    audit_result = connection.execute(text(f"""
        SELECT r.goal_id
        FROM rejected_goal AS r
        JOIN fact_goal AS g ON g.goal_id = r.goal_id
        WHERE {empty_goal_placeholder_sql('g')}
          AND r.reason LIKE
              'Incomplete API placeholder: empty 0-0 score%'
        ORDER BY r.goal_id
        FOR KEY SHARE OF r
    """))
    audit_ids = [int(goal_id) for goal_id in audit_result.scalars().all()]

    if set(goal_ids) != set(audit_ids):
        missing_audits = sorted(set(goal_ids) - set(audit_ids))
        raise RuntimeError(
            "Placeholder cleanup aborted: selected goal IDs lack matching "
            f"rejected_goal audit records: {missing_audits}"
        )

    result = connection.execute(text(f"""
        DELETE FROM fact_goal AS g
        WHERE {empty_goal_placeholder_sql('g')}
        RETURNING g.goal_id
    """))
    deleted_ids = [int(goal_id) for goal_id in result.scalars().all()]

    if len(deleted_ids) != len(goal_ids) or set(deleted_ids) != set(goal_ids):
        raise RuntimeError(
            "Placeholder cleanup selection and deletion counts differ; "
            "the loader transaction must roll back."
        )

    return sorted(deleted_ids)


def apply_goal_placeholder_remediation(staging_dir, db_engine=engine):
    stage = validate_goal_placeholder_stage(staging_dir)
    print(f"Validated remediation staging: {stage['path']}")

    removed_ids = []
    with db_engine.begin() as connection:
        selected_ids = find_empty_goal_placeholders(connection, lock=True)
        if set(selected_ids) != APPROVED_PLACEHOLDER_IDS:
            raise RuntimeError(
                "Production placeholder candidates differ from the "
                "approved staging set. "
                f"Missing: {sorted(APPROVED_PLACEHOLDER_IDS - set(selected_ids))}; "
                f"extra: {sorted(set(selected_ids) - APPROVED_PLACEHOLDER_IDS)}"
            )

        rejected_config = next(
            config for config in LOAD_CONFIG
            if config[1] == "rejected_goal"
        )
        load_table(
            connection,
            rejected_config[0],
            rejected_config[1],
            rejected_config[2],
            "incremental",
            {"rows_extracted": 0},
            processed_dir=stage["path"],
            csv_contents=stage["file_contents"][rejected_config[0]],
        )

        removed_ids = remove_empty_goal_placeholders(
            connection,
            expected_goal_ids=APPROVED_PLACEHOLDER_IDS,
        )

    print(
        "Goal-placeholder remediation committed: "
        f"{len(removed_ids):,} fact_goal rows removed; "
        f"{len(stage['validation_summary']['empty_zero_zero_placeholder_ids']):,} "
        "audit rows staged."
    )
    return removed_ids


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
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=PROCESSED_DIR,
        help="Directory containing the validated transformed CSV files.",
    )

    cleanup_group = parser.add_mutually_exclusive_group()
    cleanup_group.add_argument(
        "--dry-run-goal-placeholder-cleanup",
        action="store_true",
        help="List empty 0-0 placeholder goal IDs without running ETL."
    )
    cleanup_group.add_argument(
        "--apply-goal-placeholder-cleanup",
        action="store_true",
        help=(
            "Apply the isolated remediation from an explicit validated "
            "staging directory."
        )
    )
    parser.add_argument(
        "--staging-dir",
        type=Path,
        help=(
            "Persistent validated remediation staging directory. Required "
            "with --apply-goal-placeholder-cleanup."
        ),
    )

    args = parser.parse_args()
    mode = args.mode
    processed_dir = args.processed_dir

    if args.dry_run_goal_placeholder_cleanup:
        if args.staging_dir is not None:
            parser.error("--staging-dir is only valid for apply.")
        with engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            preview_empty_goal_placeholders(connection)
            connection.rollback()
        return

    if args.apply_goal_placeholder_cleanup:
        if args.staging_dir is None:
            parser.error(
                "--apply-goal-placeholder-cleanup requires --staging-dir."
            )
        apply_goal_placeholder_remediation(args.staging_dir)
        return

    if args.staging_dir is not None:
        parser.error("--staging-dir requires --apply-goal-placeholder-cleanup.")

    print(f"\n========== ETL LOAD STARTED: {mode.upper()} ==========\n")

    if not processed_dir.is_dir():
        raise FileNotFoundError(
            f"Processed directory not found: {processed_dir}"
        )

    run_id = create_etl_run(mode)
    print(f"ETL Run ID: {run_id}")

    metrics = {"rows_extracted": 0}
    total_rows = 0
    removed_placeholder_ids = []

    try:
        load_inputs = read_load_inputs(processed_dir, metrics)

        with engine.begin() as connection:
            for csv_name, table_name, keys in LOAD_CONFIG:
                total_rows += load_table(
                    connection,
                    csv_name,
                    table_name,
                    keys,
                    mode,
                    metrics,
                    processed_dir=processed_dir,
                    records=load_inputs[table_name],
                )

            if args.apply_goal_placeholder_cleanup:
                removed_placeholder_ids = remove_empty_goal_placeholders(
                    connection
                )

        if removed_placeholder_ids:
            print(
                "Removed empty placeholder goal rows from fact_goal: "
                f"{len(removed_placeholder_ids):,}"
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
