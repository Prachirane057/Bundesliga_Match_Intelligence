from sqlalchemy import text
from src.db import engine

print("\n========== BL2 2010 STANDINGS CORRECTION ==========\n")

with engine.begin() as connection:

    # Add source-tracking columns without disturbing existing data.
    connection.execute(text("""
        ALTER TABLE table_validation
        ADD COLUMN IF NOT EXISTS standings_source VARCHAR(40),
        ADD COLUMN IF NOT EXISTS source_note TEXT;
    """))

    # Identify existing API-sourced records.
    connection.execute(text("""
        UPDATE table_validation
        SET standings_source = 'openligadb_api',
            source_note = 'Original standings returned by OpenLigaDB API'
        WHERE standings_source IS NULL;
    """))

    # Reconstruct only BL2 2010 from independently calculated match statistics.
    result = connection.execute(text("""
        UPDATE table_validation
        SET
            official_points = computed_points,
            official_goals_for = computed_goals_for,
            official_goals_against = computed_goals_against,
            official_goal_difference =
                computed_goals_for - computed_goals_against,
            official_matches =
                computed_won + computed_draw + computed_lost,
            official_won = computed_won,
            official_draw = computed_draw,
            official_lost = computed_lost,
            points_diff = 0,
            standings_source = 'reconstructed_from_matches',
            source_note =
                'OpenLigaDB returned all-zero standings for this season. '
                'Values reconstructed from 306 completed match records.'
        WHERE league_shortcut = 'bl2'
          AND season_start_year = 2010;
    """))

    if result.rowcount != 18:
        raise ValueError(
            f"Expected to update 18 records, updated {result.rowcount}"
        )

    print(f"Reconstructed records: {result.rowcount}")

    # Verify the correction.
    rows = connection.execute(text("""
        SELECT
            standings_source,
            COUNT(*) AS records,
            COUNT(*) FILTER (
                WHERE official_points <> computed_points
                   OR official_goals_for <> computed_goals_for
                   OR official_goals_against <> computed_goals_against
                   OR official_won <> computed_won
                   OR official_draw <> computed_draw
                   OR official_lost <> computed_lost
            ) AS mismatches
        FROM table_validation
        GROUP BY standings_source
        ORDER BY standings_source;
    """)).mappings().all()

    print("\n========== SOURCE AND QUALITY VERIFICATION ==========\n")

    for row in rows:
        print(
            f"{row['standings_source']:<30} "
            f"Records: {row['records']} | "
            f"Mismatches: {row['mismatches']}"
        )

print("\nBL2 2010 CORRECTION COMMITTED SUCCESSFULLY.")
