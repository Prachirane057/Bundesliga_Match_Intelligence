import os

import pandas as pd
import pytest
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    select,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from src.db import DATABASE_URL
from src.load.load_data import load_table


def _standings_record(team_id, official_points, points_diff):
    return {
        "league_shortcut": "bl1",
        "season_start_year": 2024,
        "team_id": team_id,
        "official_points": official_points,
        "computed_points": official_points - points_diff,
        "points_diff": points_diff,
        "official_goals_for": 10,
        "official_goals_against": 5,
        "official_goal_difference": 5,
        "official_matches": 4,
        "official_won": 3,
        "official_draw": 1,
        "official_lost": 0,
        "computed_goals_for": 10,
        "computed_goals_against": 5,
        "computed_won": 3,
        "computed_draw": 1,
        "computed_lost": 0,
        "standings_source": "openligadb_api",
        "source_note": "Official standings retrieved from OpenLigaDB API.",
    }


def test_standings_incremental_upsert_and_rollback_in_isolated_postgres(
    tmp_path,
):
    database_url = os.environ.get("BUNDESLIGA_ETL_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set BUNDESLIGA_ETL_TEST_DATABASE_URL to an isolated test DB.")

    test_url = make_url(database_url)
    project_url = make_url(DATABASE_URL)
    if (
        not test_url.database
        or not test_url.database.startswith("bmi_etl_test_")
        or test_url.database == project_url.database
    ):
        pytest.fail("Refusing to connect integration test to a non-test database.")

    test_engine = create_engine(database_url, pool_pre_ping=True)
    metadata = MetaData()
    leagues = Table(
        "dim_league",
        metadata,
        Column("league_shortcut", String(10), primary_key=True),
    )
    teams = Table(
        "dim_team",
        metadata,
        Column("team_id", Integer, primary_key=True),
    )
    standings = Table(
        "table_validation",
        metadata,
        Column(
            "league_shortcut",
            String(10),
            ForeignKey("dim_league.league_shortcut"),
            primary_key=True,
        ),
        Column("season_start_year", Integer, primary_key=True),
        Column(
            "team_id",
            Integer,
            ForeignKey("dim_team.team_id"),
            primary_key=True,
        ),
        Column("official_points", Integer, nullable=False),
        Column("computed_points", Integer, nullable=False),
        Column("points_diff", Integer, nullable=False),
        Column("official_goals_for", Integer),
        Column("official_goals_against", Integer),
        Column("official_goal_difference", Integer),
        Column("official_matches", Integer),
        Column("official_won", Integer),
        Column("official_draw", Integer),
        Column("official_lost", Integer),
        Column("computed_goals_for", Integer),
        Column("computed_goals_against", Integer),
        Column("computed_won", Integer),
        Column("computed_draw", Integer),
        Column("computed_lost", Integer),
        Column("standings_source", String(40)),
        Column("source_note", Text),
    )

    first = _standings_record(1, 3, 0)
    second = _standings_record(2, 1, 0)
    initial = []
    for row in (first, second):
        stored = row.copy()
        stored["points_diff"] = 0
        initial.append(stored)

    try:
        with test_engine.connect() as connection:
            assert connection.execute(
                text("SELECT current_database()")
            ).scalar_one() == test_url.database
            existing_tables = connection.execute(text("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('dim_league', 'dim_team', 'table_validation')
            """)).scalar_one()
            assert existing_tables == 0

        metadata.create_all(test_engine)
        with test_engine.begin() as connection:
            connection.execute(leagues.insert(), {
                "league_shortcut": "bl1",
            })
            connection.execute(teams.insert(), [
                {"team_id": 1}, {"team_id": 2}, {"team_id": 3}
            ])
            connection.execute(standings.insert(), initial)

        csv_path = tmp_path / "standings.csv"
        pd.DataFrame([first, second]).to_csv(csv_path, index=False)
        with test_engine.begin() as connection:
            changed = load_table(
                connection,
                "standings.csv",
                "table_validation",
                ["league_shortcut", "season_start_year", "team_id"],
                "incremental",
                {"rows_extracted": 0},
                processed_dir=tmp_path,
            )
        assert changed == 0

        updated = _standings_record(1, 4, 1)
        pd.DataFrame([updated, second]).to_csv(csv_path, index=False)
        with test_engine.begin() as connection:
            changed = load_table(
                connection,
                "standings.csv",
                "table_validation",
                ["league_shortcut", "season_start_year", "team_id"],
                "incremental",
                {"rows_extracted": 0},
                processed_dir=tmp_path,
            )
        assert changed == 1

        with test_engine.begin() as connection:
            unchanged = load_table(
                connection,
                "standings.csv",
                "table_validation",
                ["league_shortcut", "season_start_year", "team_id"],
                "incremental",
                {"rows_extracted": 0},
                processed_dir=tmp_path,
            )
        assert unchanged == 0

        stored = test_engine.connect()
        try:
            assert stored.execute(
                select(standings.c.official_points).where(
                    standings.c.team_id == 1
                )
            ).scalar_one() == 4
            assert stored.execute(
                select(standings.c.points_diff).where(
                    standings.c.team_id == 1
                )
            ).scalar_one() == 1
            assert stored.execute(
                select(standings).where(standings.c.team_id == 2)
            ).mappings().one()["source_note"] == second["source_note"]
            assert stored.execute(
                select(standings)
            ).fetchall().__len__() == 2
        finally:
            stored.close()

        invalid = updated.copy()
        invalid["team_id"] = 3
        invalid.pop("computed_points")
        invalid_csv = tmp_path / "invalid.csv"
        pd.DataFrame([invalid]).to_csv(invalid_csv, index=False)

        next_update = _standings_record(1, 8, 5)
        pd.DataFrame([next_update]).to_csv(csv_path, index=False)
        with pytest.raises(IntegrityError):
            with test_engine.begin() as connection:
                load_table(
                    connection,
                    "standings.csv",
                    "table_validation",
                    ["league_shortcut", "season_start_year", "team_id"],
                    "incremental",
                    {"rows_extracted": 0},
                    processed_dir=tmp_path,
                )
                load_table(
                    connection,
                    "invalid.csv",
                    "table_validation",
                    ["league_shortcut", "season_start_year", "team_id"],
                    "incremental",
                    {"rows_extracted": 0},
                    processed_dir=tmp_path,
                )

        with test_engine.connect() as connection:
            assert connection.execute(
                select(standings.c.official_points).where(
                    standings.c.team_id == 1
                )
            ).scalar_one() == 4
            assert connection.execute(
                select(standings)
            ).fetchall().__len__() == 2
    finally:
        metadata.drop_all(test_engine)
        test_engine.dispose()
