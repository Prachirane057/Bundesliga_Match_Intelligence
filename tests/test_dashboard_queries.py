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


def test_goal_overview_uses_scoreboards_for_total_goals(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE fact_match (
                match_id INTEGER PRIMARY KEY,
                league_shortcut TEXT,
                season_start_year INTEGER,
                matchday INTEGER,
                home_team_id INTEGER,
                away_team_id INTEGER,
                home_goals_ft INTEGER,
                away_goals_ft INTEGER,
                is_finished BOOLEAN
            )
        """))
        connection.execute(text("""
            CREATE TABLE fact_goal (
                goal_id INTEGER PRIMARY KEY,
                match_id INTEGER,
                minute INTEGER,
                is_penalty BOOLEAN,
                is_own_goal BOOLEAN,
                is_overtime BOOLEAN,
                scoring_team_id INTEGER
            )
        """))
        connection.execute(text("""
            INSERT INTO fact_match VALUES
                (1, 'bl1', 2024, 1, 10, 20, 2, 1, TRUE),
                (2, 'bl1', 2024, 1, 20, 10, 0, 0, TRUE)
        """))
        connection.execute(text("""
            INSERT INTO fact_goal VALUES
                (1, 1, 12, FALSE, FALSE, FALSE, NULL)
        """))

    monkeypatch.setattr(queries, "engine", engine)

    overview = queries.get_goal_overview("bl1", 2024).iloc[0]

    assert overview["total_goals"] == 3
    assert overview["goals_per_match"] == 1.5
    assert overview["home_goals"] == 2
    assert overview["away_goals"] == 1
    assert overview["recorded_goal_events"] == 1
    assert overview["event_mismatch_matches"] == 1
    assert overview["unassigned_goal_events"] == 1

    engine.dispose()


def test_sql_analysis_includes_all_30_queries():
    from src.analytics.run_sql_analysis import (
        QUERIES,
        load_extended_queries,
    )

    queries_by_name = {**QUERIES, **load_extended_queries()}

    assert len(queries_by_name) == 30
    assert all(
        any(name.startswith(f"Q{number:02d}_") for name in queries_by_name)
        for number in range(1, 31)
    )
