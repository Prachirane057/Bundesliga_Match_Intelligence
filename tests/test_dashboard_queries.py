import pytest
from sqlalchemy import create_engine, text

from app import queries


@pytest.fixture
def etl_log_engine():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE etl_run_log (
                run_id INTEGER PRIMARY KEY,
                pipeline_step TEXT,
                status TEXT,
                rows_extracted INTEGER,
                rows_loaded INTEGER,
                started_at TEXT,
                finished_at TEXT,
                error_message TEXT
            )
        """))
        connection.execute(text("""
            INSERT INTO etl_run_log VALUES
                (1, 'full_refresh', 'SUCCESS', 100, 100,
                 '2026-01-01 10:00:00', '2026-01-01 10:01:00', NULL),
                (2, 'standings', 'FAILED', 20, 0,
                 '2026-01-02 10:00:00', '2026-01-02 10:01:00', 'load failed'),
                (3, 'data_quality_checks', 'FAILED', 13, 0,
                 '2026-01-03 10:00:00', '2026-01-03 10:01:00', 'check failed'),
                (4, 'incremental', 'SUCCESS', 200, 200,
                 '2026-01-04 10:00:00', '2026-01-04 10:01:00', NULL)
        """))
    yield engine
    engine.dispose()


def test_etl_monitor_excludes_data_quality_runs(monkeypatch, etl_log_engine):
    monkeypatch.setattr(queries, "engine", etl_log_engine)

    summary = queries.get_etl_summary().iloc[0]
    history = queries.get_etl_history()

    assert int(summary["total_runs"]) == 3
    assert int(summary["successful_runs"]) == 2
    assert int(summary["unsuccessful_runs"]) == 1
    assert summary["latest_status"] == "SUCCESS"
    assert summary["latest_step"] == "incremental"
    assert list(history["pipeline_step"]) == [
        "incremental",
        "standings",
        "full_refresh",
    ]
    assert "data_quality_checks" not in set(history["pipeline_step"])
