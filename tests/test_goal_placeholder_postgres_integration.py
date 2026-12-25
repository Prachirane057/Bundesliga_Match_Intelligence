import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from src.db import DATABASE_URL
from src.load.load_data import (
    apply_goal_placeholder_remediation,
    remove_empty_goal_placeholders,
)
from src.quality.goal_placeholder_staging import APPROVED_PLACEHOLDER_IDS


def test_staged_audits_and_placeholder_cleanup_in_isolated_postgres():
    database_url = os.environ.get(
        "BUNDESLIGA_GOAL_TEST_DATABASE_URL"
    )
    staging_dir = os.environ.get("BUNDESLIGA_GOAL_STAGING_DIR")
    if not database_url or not staging_dir:
        pytest.skip(
            "Set isolated test database and persistent staging directory."
        )

    test_url = make_url(database_url)
    project_url = make_url(DATABASE_URL)
    if (
        not test_url.database.startswith("bmi_goal_cleanup_test_")
        or test_url.database == project_url.database
    ):
        pytest.fail("Refusing to connect integration test to a non-test database.")

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            current_database = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()
            assert current_database == test_url.database
            assert connection.execute(text("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('fact_goal', 'rejected_goal')
            """)).scalar_one() == 0

            connection.execute(text("""
                CREATE TABLE fact_goal (
                    goal_id INTEGER PRIMARY KEY,
                    minute INTEGER,
                    scorer_id INTEGER,
                    scorer_name TEXT,
                    scoring_team_id INTEGER,
                    score_home_after INTEGER,
                    score_away_after INTEGER,
                    is_penalty BOOLEAN,
                    is_own_goal BOOLEAN,
                    is_overtime BOOLEAN,
                    comment TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE rejected_goal (
                    goal_id INTEGER PRIMARY KEY,
                    source_file VARCHAR(150) NOT NULL,
                    match_id INTEGER,
                    reason TEXT NOT NULL,
                    raw_goal TEXT
                )
            """))

            candidates = [
                {
                    "goal_id": goal_id,
                    "minute": None,
                    "scorer_id": None,
                    "scorer_name": None,
                    "scoring_team_id": None,
                    "score_home_after": 0,
                    "score_away_after": 0,
                    "is_penalty": False,
                    "is_own_goal": False,
                    "is_overtime": False,
                    "comment": None,
                }
                for goal_id in sorted(APPROVED_PLACEHOLDER_IDS)
            ]
            connection.execute(text("""
                INSERT INTO fact_goal (
                    goal_id, minute, scorer_id, scorer_name,
                    scoring_team_id, score_home_after, score_away_after,
                    is_penalty, is_own_goal, is_overtime, comment
                ) VALUES (
                    :goal_id, :minute, :scorer_id, :scorer_name,
                    :scoring_team_id, :score_home_after, :score_away_after,
                    :is_penalty, :is_own_goal, :is_overtime, :comment
                )
            """), candidates)

            metadata_events = [
                {
                    "goal_id": 200000 + index,
                    "minute": 30,
                    "scorer_id": 300000 + index,
                    "scorer_name": "Test scorer",
                    "scoring_team_id": None,
                    "score_home_after": 0,
                    "score_away_after": 0,
                    "is_penalty": False,
                    "is_own_goal": False,
                    "is_overtime": False,
                    "comment": None,
                }
                for index in range(41)
            ]
            connection.execute(text("""
                INSERT INTO fact_goal (
                    goal_id, minute, scorer_id, scorer_name,
                    scoring_team_id, score_home_after, score_away_after,
                    is_penalty, is_own_goal, is_overtime, comment
                ) VALUES (
                    :goal_id, :minute, :scorer_id, :scorer_name,
                    :scoring_team_id, :score_home_after, :score_away_after,
                    :is_penalty, :is_own_goal, :is_overtime, :comment
                )
            """), metadata_events)

            connection.execute(text("""
                INSERT INTO fact_goal (
                    goal_id, minute, scorer_id, scorer_name,
                    scoring_team_id, score_home_after, score_away_after,
                    is_penalty, is_own_goal, is_overtime, comment
                ) VALUES (
                    4140, NULL, NULL, NULL, NULL, NULL, NULL,
                    FALSE, FALSE, FALSE, NULL
                )
            """))

        assert apply_goal_placeholder_remediation(
            Path(staging_dir),
            db_engine=engine,
        ) == sorted(APPROVED_PLACEHOLDER_IDS)

        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT COUNT(*) FROM fact_goal")
            ).scalar_one() == 42
            assert connection.execute(
                text("SELECT COUNT(*) FROM rejected_goal")
            ).scalar_one() == 54
            assert connection.execute(text("""
                SELECT COUNT(*)
                FROM fact_goal
                WHERE score_home_after = 0 AND score_away_after = 0
                  AND scorer_id IS NOT NULL
            """)).scalar_one() == 41
            assert connection.execute(text("""
                SELECT COUNT(*) FROM fact_goal WHERE goal_id = 4140
            """)).scalar_one() == 1
            assert connection.execute(text("""
                SELECT COUNT(*) FROM fact_goal g
                WHERE g.minute IS NULL AND g.scorer_id IS NULL
                  AND NULLIF(BTRIM(g.scorer_name), '') IS NULL
                  AND g.scoring_team_id IS NULL
                  AND g.score_home_after = 0 AND g.score_away_after = 0
                  AND g.is_penalty IS NOT TRUE
                  AND g.is_own_goal IS NOT TRUE
                  AND g.is_overtime IS NOT TRUE
                  AND NULLIF(BTRIM(g.comment), '') IS NULL
            """)).scalar_one() == 0

        with engine.begin() as connection:
            connection.execute(text("""
                INSERT INTO fact_goal (
                    goal_id, score_home_after, score_away_after,
                    is_penalty, is_own_goal, is_overtime
                ) VALUES
                    (900001, 0, 0, FALSE, FALSE, FALSE),
                    (900002, 0, 0, FALSE, FALSE, FALSE)
            """))
            connection.execute(text("""
                INSERT INTO rejected_goal (
                    goal_id, source_file, reason, raw_goal
                ) VALUES (
                    900001, 'test.json',
                    'Incomplete API placeholder: empty 0-0 score and no event metadata',
                    '{}'
                )
            """))

        with pytest.raises(RuntimeError, match="lack matching rejected_goal"):
            with engine.begin() as connection:
                connection.execute(text("""
                    INSERT INTO rejected_goal (
                        goal_id, source_file, reason, raw_goal
                    ) VALUES (900099, 'test.json', 'transactional side effect', '{}')
                """))
                remove_empty_goal_placeholders(connection)

        with engine.connect() as connection:
            assert connection.execute(text("""
                SELECT COUNT(*) FROM fact_goal
                WHERE goal_id IN (900001, 900002)
            """)).scalar_one() == 2
            assert connection.execute(text("""
                SELECT COUNT(*) FROM rejected_goal WHERE goal_id = 900099
            """)).scalar_one() == 0

        with engine.begin() as connection:
            connection.execute(text("""
                INSERT INTO rejected_goal (
                    goal_id, source_file, reason, raw_goal
                ) VALUES (
                    900002, 'test.json',
                    'Incomplete API placeholder: empty 0-0 score and no event metadata',
                    '{}'
                )
            """))
            connection.execute(text("""
                INSERT INTO fact_goal (
                    goal_id, score_home_after, score_away_after,
                    is_penalty, is_own_goal, is_overtime
                ) VALUES (900003, 0, 0, FALSE, FALSE, FALSE)
            """))
            connection.execute(text("""
                INSERT INTO rejected_goal (
                    goal_id, source_file, reason, raw_goal
                ) VALUES (
                    900003, 'test.json',
                    'Incomplete API placeholder: empty 0-0 score and no event metadata',
                    '{}'
                )
            """))
            connection.execute(text("""
                CREATE FUNCTION suppress_test_goal_delete() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF OLD.goal_id = 900003 THEN
                        RETURN NULL;
                    END IF;
                    RETURN OLD;
                END;
                $$
            """))
            connection.execute(text("""
                CREATE TRIGGER suppress_test_goal_delete
                BEFORE DELETE ON fact_goal
                FOR EACH ROW EXECUTE FUNCTION suppress_test_goal_delete()
            """))

        with pytest.raises(RuntimeError, match="selection and deletion counts differ"):
            with engine.begin() as connection:
                remove_empty_goal_placeholders(
                    connection,
                    expected_goal_ids={900001, 900002, 900003},
                )

        with engine.begin() as connection:
            assert connection.execute(text("""
                SELECT COUNT(*) FROM fact_goal
                WHERE goal_id IN (900001, 900002, 900003)
            """)).scalar_one() == 3
            connection.execute(text("""
                DROP TRIGGER suppress_test_goal_delete ON fact_goal
            """))
            connection.execute(text("DROP FUNCTION suppress_test_goal_delete()"))
    finally:
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS fact_goal"))
            connection.execute(text("DROP TABLE IF EXISTS rejected_goal"))
        engine.dispose()
