from pathlib import Path
from collections import defaultdict

import pandas as pd
from sqlalchemy import text, MetaData, Table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db import engine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STANDINGS_FILE = PROJECT_ROOT / "data" / "processed" / "standings.csv"

RECONSTRUCTED_SEASON = ("bl2", 2010)

SOURCE_API = "openligadb_api"
SOURCE_RECONSTRUCTED = "reconstructed_from_matches"


def main():
    print("\n========== STANDINGS RECONCILIATION STARTED ==========\n")

    if not STANDINGS_FILE.exists():
        raise FileNotFoundError(f"Missing file: {STANDINGS_FILE}")

    official_df = pd.read_csv(STANDINGS_FILE)

    required_columns = [
        "league_shortcut",
        "season_start_year",
        "team_id",
        "official_points",
        "official_goals_for",
        "official_goals_against",
        "official_goal_difference",
        "official_matches",
        "official_won",
        "official_draw",
        "official_lost",
    ]

    missing = set(required_columns) - set(official_df.columns)
    if missing:
        raise ValueError(f"Missing standings CSV columns: {sorted(missing)}")

    if official_df.duplicated(
        subset=["league_shortcut", "season_start_year", "team_id"]
    ).any():
        raise ValueError("Duplicate official standings keys detected.")

    with engine.begin() as connection:

        # Store the provenance of official/reconstructed standings.
        connection.execute(text("""
            ALTER TABLE table_validation
            ADD COLUMN IF NOT EXISTS standings_source VARCHAR(40),
            ADD COLUMN IF NOT EXISTS source_note TEXT;
        """))

        match_rows = connection.execute(text("""
            SELECT
                league_shortcut,
                season_start_year,
                home_team_id,
                away_team_id,
                home_goals_ft,
                away_goals_ft
            FROM fact_match
            WHERE is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        """)).mappings().all()

        print(f"Finished matches used: {len(match_rows):,}")

        computed = defaultdict(lambda: {
            "computed_matches": 0,
            "computed_goals_for": 0,
            "computed_goals_against": 0,
            "computed_won": 0,
            "computed_draw": 0,
            "computed_lost": 0,
            "computed_points": 0,
        })

        for match in match_rows:
            league = match["league_shortcut"]
            season = int(match["season_start_year"])
            home_id = int(match["home_team_id"])
            away_id = int(match["away_team_id"])
            home_goals = int(match["home_goals_ft"])
            away_goals = int(match["away_goals_ft"])

            home = computed[(league, season, home_id)]
            away = computed[(league, season, away_id)]

            home["computed_matches"] += 1
            away["computed_matches"] += 1

            home["computed_goals_for"] += home_goals
            home["computed_goals_against"] += away_goals

            away["computed_goals_for"] += away_goals
            away["computed_goals_against"] += home_goals

            if home_goals > away_goals:
                home["computed_won"] += 1
                home["computed_points"] += 3
                away["computed_lost"] += 1

            elif home_goals < away_goals:
                away["computed_won"] += 1
                away["computed_points"] += 3
                home["computed_lost"] += 1

            else:
                home["computed_draw"] += 1
                away["computed_draw"] += 1
                home["computed_points"] += 1
                away["computed_points"] += 1

        if len(match_rows) != 9792:
            raise ValueError(
                f"Expected 9,792 finished matches, found {len(match_rows)}"
            )

        records = []

        for row in official_df.to_dict(orient="records"):
            key = (
                row["league_shortcut"],
                int(row["season_start_year"]),
                int(row["team_id"]),
            )

            if key not in computed:
                raise ValueError(
                    f"No computed match data found for official team: {key}"
                )

            stats = computed[key]

            # BL2 2010 API standings were all zero.
            # Reconstruct these 18 records from completed match results.
            if key[:2] == RECONSTRUCTED_SEASON:
                official_points = stats["computed_points"]
                official_goals_for = stats["computed_goals_for"]
                official_goals_against = stats["computed_goals_against"]
                official_goal_difference = (
                    official_goals_for - official_goals_against
                )
                official_matches = stats["computed_matches"]
                official_won = stats["computed_won"]
                official_draw = stats["computed_draw"]
                official_lost = stats["computed_lost"]

                standings_source = SOURCE_RECONSTRUCTED
                source_note = (
                    "OpenLigaDB returned all-zero standings for BL2 2010. "
                    "Official comparison values reconstructed from "
                    "306 completed match records."
                )

            else:
                official_points = int(row["official_points"])
                official_goals_for = int(row["official_goals_for"])
                official_goals_against = int(row["official_goals_against"])
                official_goal_difference = int(
                    row["official_goal_difference"]
                )
                official_matches = int(row["official_matches"])
                official_won = int(row["official_won"])
                official_draw = int(row["official_draw"])
                official_lost = int(row["official_lost"])

                standings_source = SOURCE_API
                source_note = (
                    "Official standings retrieved from OpenLigaDB API."
                )

            record = {
                "league_shortcut": key[0],
                "season_start_year": key[1],
                "team_id": key[2],

                "official_points": official_points,
                "official_goals_for": official_goals_for,
                "official_goals_against": official_goals_against,
                "official_goal_difference": official_goal_difference,
                "official_matches": official_matches,
                "official_won": official_won,
                "official_draw": official_draw,
                "official_lost": official_lost,

                "computed_points": stats["computed_points"],
                "computed_goals_for": stats["computed_goals_for"],
                "computed_goals_against": stats["computed_goals_against"],
                "computed_won": stats["computed_won"],
                "computed_draw": stats["computed_draw"],
                "computed_lost": stats["computed_lost"],

                "standings_source": standings_source,
                "source_note": source_note,
            }

            record["points_diff"] = (
                record["official_points"] - record["computed_points"]
            )

            records.append(record)

        if len(records) != 576:
            raise ValueError(
                f"Expected 576 reconciliation records, got {len(records)}"
            )

        metadata = MetaData()

        validation_table = Table(
            "table_validation",
            metadata,
            autoload_with=connection
        )

        statement = pg_insert(validation_table).values(records)

        update_columns = {
            column.name: getattr(statement.excluded, column.name)
            for column in validation_table.columns
            if column.name not in (
                "league_shortcut",
                "season_start_year",
                "team_id",
            )
        }

        statement = statement.on_conflict_do_update(
            index_elements=[
                validation_table.c.league_shortcut,
                validation_table.c.season_start_year,
                validation_table.c.team_id,
            ],
            set_=update_columns
        )

        connection.execute(statement)

        total = connection.execute(text("""
            SELECT COUNT(*)
            FROM table_validation
        """)).scalar_one()

        mismatch_counts = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (
                    WHERE official_points <> computed_points
                ) AS points_mismatches,

                COUNT(*) FILTER (
                    WHERE official_goals_for <> computed_goals_for
                ) AS goals_for_mismatches,

                COUNT(*) FILTER (
                    WHERE official_goals_against <> computed_goals_against
                ) AS goals_against_mismatches,

                COUNT(*) FILTER (
                    WHERE official_won <> computed_won
                ) AS wins_mismatches,

                COUNT(*) FILTER (
                    WHERE official_draw <> computed_draw
                ) AS draws_mismatches,

                COUNT(*) FILTER (
                    WHERE official_lost <> computed_lost
                ) AS losses_mismatches,

                COUNT(*) FILTER (
                    WHERE official_matches <>
                        computed_won + computed_draw + computed_lost
                ) AS matches_mismatches

            FROM table_validation
        """)).mappings().one()

        source_counts = connection.execute(text("""
            SELECT standings_source, COUNT(*) AS records
            FROM table_validation
            GROUP BY standings_source
            ORDER BY standings_source
        """)).mappings().all()

        print("\n========== RECONCILIATION RESULTS ==========\n")
        print(f"Official team-season records : {len(records):,}")
        print(f"Database validation records  : {total:,}")

        for name, count in mismatch_counts.items():
            status = "PASS" if count == 0 else "MISMATCH"
            print(f"{name:<25}: {count:>4}  [{status}]")

        print("\n========== STANDINGS SOURCE SUMMARY ==========\n")

        for row in source_counts:
            print(
                f"{row['standings_source']:<30} "
                f"Records: {row['records']}"
            )

        print("\n========== POINTS DIFFERENCE SUMMARY ==========\n")

        difference_summary = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE points_diff = 0) AS exact_matches,
                COUNT(*) FILTER (WHERE points_diff <> 0) AS differences,
                MIN(points_diff) AS minimum_difference,
                MAX(points_diff) AS maximum_difference
            FROM table_validation
        """)).mappings().one()

        print(f"Exact points matches : {difference_summary['exact_matches']}")
        print(f"Points differences   : {difference_summary['differences']}")
        print(f"Minimum difference   : {difference_summary['minimum_difference']}")
        print(f"Maximum difference   : {difference_summary['maximum_difference']}")

        if total != 576 or any(value != 0 for value in mismatch_counts.values()):
            raise ValueError(
                "Standings reconciliation failed. Check mismatch results."
            )

        print("\nReconciliation records saved successfully.")


if __name__ == "__main__":
    main()
