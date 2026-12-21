from sqlalchemy import text
from src.db import engine

with engine.connect() as connection:

    print("\n========== MISMATCHES BY LEAGUE AND SEASON ==========\n")

    rows = connection.execute(text("""
        SELECT
            league_shortcut,
            season_start_year,
            COUNT(*) AS total_teams,
            COUNT(*) FILTER (
                WHERE official_points <> computed_points
                   OR official_goals_for <> computed_goals_for
                   OR official_goals_against <> computed_goals_against
                   OR official_won <> computed_won
                   OR official_draw <> computed_draw
                   OR official_lost <> computed_lost
            ) AS mismatched_teams
        FROM table_validation
        GROUP BY league_shortcut, season_start_year
        ORDER BY season_start_year, league_shortcut
    """)).mappings().all()

    for row in rows:
        print(
            f"{row['league_shortcut']} | {row['season_start_year']} "
            f"| Teams: {row['total_teams']} "
            f"| Mismatches: {row['mismatched_teams']}"
        )

    print("\n========== MISMATCHED TEAM DETAILS ==========\n")

    rows = connection.execute(text("""
        SELECT
            league_shortcut,
            season_start_year,
            team_id,
            official_points,
            computed_points,
            points_diff,
            official_matches,
            computed_won + computed_draw + computed_lost AS computed_matches,
            official_goals_for,
            computed_goals_for,
            official_goals_against,
            computed_goals_against
        FROM table_validation
        WHERE official_points <> computed_points
           OR official_goals_for <> computed_goals_for
           OR official_goals_against <> computed_goals_against
           OR official_won <> computed_won
           OR official_draw <> computed_draw
           OR official_lost <> computed_lost
        ORDER BY league_shortcut, season_start_year, team_id
    """)).mappings().all()

    for row in rows:
        print(dict(row))
