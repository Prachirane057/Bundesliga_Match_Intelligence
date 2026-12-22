# TOUCHLINE//IQ - Database query layer

import pandas as pd
from sqlalchemy import text
from src.db import engine


def read_query(sql, params=None):
    with engine.connect() as connection:
        return pd.read_sql_query(text(sql), connection, params=params or {})


def get_filter_options():
    leagues = read_query("""
        SELECT DISTINCT league_shortcut
        FROM fact_match
        WHERE is_finished = TRUE
        ORDER BY league_shortcut
    """)
    seasons = read_query("""
        SELECT DISTINCT season_start_year
        FROM fact_match
        WHERE is_finished = TRUE
        ORDER BY season_start_year DESC
    """)
    return leagues["league_shortcut"].tolist(), [
        int(x) for x in seasons["season_start_year"].tolist()
    ]


def get_overview_metrics(league, season):
    return read_query("""
        SELECT
            COUNT(*) AS matches,
            COUNT(DISTINCT home_team_id) +
                COUNT(DISTINCT away_team_id) AS team_appearances,
            COALESCE(SUM(home_goals_ft + away_goals_ft), 0) AS goals,
            ROUND(
                AVG(home_goals_ft + away_goals_ft)::numeric, 2
            ) AS goals_per_match,
            COUNT(*) FILTER (
                WHERE home_goals_ft > away_goals_ft
            ) AS home_wins,
            COUNT(*) FILTER (
                WHERE home_goals_ft = away_goals_ft
            ) AS draws,
            COUNT(*) FILTER (
                WHERE home_goals_ft < away_goals_ft
            ) AS away_wins,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft > away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS home_win_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft = away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS draw_pct,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE home_goals_ft < away_goals_ft
                ) / NULLIF(COUNT(*), 0), 1
            ) AS away_win_pct
        FROM fact_match
        WHERE league_shortcut = :league
          AND season_start_year = :season
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
    """, {"league": league, "season": season}).iloc[0]


def get_season_trend(league):
    return read_query("""
        SELECT
            season_start_year,
            COUNT(*) AS matches,
            SUM(home_goals_ft + away_goals_ft) AS goals,
            ROUND(
                AVG(home_goals_ft + away_goals_ft)::numeric, 2
            ) AS goals_per_match,
            ROUND(
                100.0 * AVG(
                    CASE WHEN home_goals_ft > away_goals_ft
                    THEN 1.0 ELSE 0.0 END
                ), 1
            ) AS home_win_pct,
            ROUND(
                AVG(home_goals_ft - away_goals_ft)::numeric, 2
            ) AS home_goal_difference
        FROM fact_match
        WHERE league_shortcut = :league
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        GROUP BY season_start_year
        ORDER BY season_start_year
    """, {"league": league})


def get_standings(league, season):
    return read_query("""
        SELECT
            t.team_name AS team,
            v.official_matches AS played,
            v.official_won AS wins,
            v.official_draw AS draws,
            v.official_lost AS losses,
            v.official_goals_for AS goals_for,
            v.official_goals_against AS goals_against,
            v.official_goal_difference AS goal_difference,
            v.official_points AS points,
            v.standings_source AS source
        FROM table_validation v
        JOIN dim_team t ON t.team_id = v.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
        ORDER BY
            v.official_points DESC,
            v.official_goal_difference DESC,
            v.official_goals_for DESC,
            t.team_name
    """, {"league": league, "season": season})


def get_recent_matches(league, season, limit=12):
    return read_query("""
        SELECT
            m.kickoff_utc,
            m.matchday,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft AS home_goals,
            m.away_goals_ft AS away_goals,
            CASE
                WHEN m.home_goals_ft > m.away_goals_ft THEN 'HOME WIN'
                WHEN m.home_goals_ft < m.away_goals_ft THEN 'AWAY WIN'
                ELSE 'DRAW'
            END AS result
        FROM fact_match m
        JOIN dim_team h ON h.team_id = m.home_team_id
        JOIN dim_team a ON a.team_id = m.away_team_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
        ORDER BY m.kickoff_utc DESC, m.match_id DESC
        LIMIT :limit
    """, {"league": league, "season": season, "limit": limit})


def get_database_counts():
    return read_query("""
        SELECT
            (SELECT COUNT(*) FROM fact_match) AS matches,
            (SELECT COUNT(*) FROM fact_goal) AS goals,
            (SELECT COUNT(*) FROM dim_team) AS teams,
            (SELECT COUNT(*) FROM dim_venue) AS venues,
            (SELECT COUNT(*) FROM elo_rating) AS elo_records,
            (SELECT COUNT(*) FROM sim_results) AS simulation_records
    """).iloc[0]

# ============================================================
# TEAM INTELLIGENCE QUERIES
# ============================================================

def get_team_performance(league, season):
    return read_query("""
        WITH team_match_results AS (
            SELECT
                home_team_id AS team_id,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'W'
                    WHEN home_goals_ft = away_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                away_team_id AS team_id,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'W'
                    WHEN away_goals_ft = home_goals_ft THEN 'D'
                    ELSE 'L'
                END AS result,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        team_totals AS (
            SELECT
                team_id,
                COUNT(*) AS played,
                COUNT(*) FILTER (WHERE result = 'W') AS wins,
                COUNT(*) FILTER (WHERE result = 'D') AS draws,
                COUNT(*) FILTER (WHERE result = 'L') AS losses,
                SUM(goals_for) AS goals_for,
                SUM(goals_against) AS goals_against,
                SUM(points) AS calculated_points
            FROM team_match_results
            GROUP BY team_id
        )
        SELECT
            t.team_id,
            t.team_name,
            COALESCE(x.played, 0) AS played,
            COALESCE(x.wins, 0) AS wins,
            COALESCE(x.draws, 0) AS draws,
            COALESCE(x.losses, 0) AS losses,
            COALESCE(x.goals_for, 0) AS goals_for,
            COALESCE(x.goals_against, 0) AS goals_against,
            COALESCE(x.goals_for, 0) -
                COALESCE(x.goals_against, 0) AS goal_difference,
            COALESCE(x.calculated_points, 0) AS calculated_points,
            v.official_points,
            ROUND(
                COALESCE(x.goals_for, 0)::numeric /
                NULLIF(x.played, 0), 2
            ) AS goals_for_per_match,
            ROUND(
                COALESCE(x.goals_against, 0)::numeric /
                NULLIF(x.played, 0), 2
            ) AS goals_against_per_match
        FROM table_validation v
        JOIN dim_team t ON t.team_id = v.team_id
        LEFT JOIN team_totals x ON x.team_id = t.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
        ORDER BY
            v.official_points DESC,
            v.official_goal_difference DESC,
            v.official_goals_for DESC,
            t.team_name
    """, {"league": league, "season": season})


def get_team_home_away(league, season, team_id):
    return read_query("""
        WITH venue_results AS (
            SELECT
                home_team_id AS team_id,
                'Home' AS venue,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                away_team_id AS team_id,
                'Away' AS venue,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        )
        SELECT
            venue,
            COUNT(*) AS played,
            COUNT(*) FILTER (
                WHERE goals_for > goals_against
            ) AS wins,
            COUNT(*) FILTER (
                WHERE goals_for = goals_against
            ) AS draws,
            COUNT(*) FILTER (
                WHERE goals_for < goals_against
            ) AS losses,
            SUM(goals_for) AS goals_for,
            SUM(goals_against) AS goals_against,
            SUM(
                CASE
                    WHEN goals_for > goals_against THEN 3
                    WHEN goals_for = goals_against THEN 1
                    ELSE 0
                END
            ) AS points
        FROM venue_results
        WHERE team_id = :team_id
        GROUP BY venue
        ORDER BY CASE WHEN venue = 'Home' THEN 1 ELSE 2 END
    """, {
        "league": league,
        "season": season,
        "team_id": team_id,
    })


def get_team_matchday_progress(league, season, team_id):
    return read_query("""
        WITH team_fixtures AS (
            SELECT
                matchday,
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 3
                    WHEN home_goals_ft = away_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND home_team_id = :team_id
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL

            UNION ALL

            SELECT
                matchday,
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 3
                    WHEN away_goals_ft = home_goals_ft THEN 1
                    ELSE 0
                END AS points
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND away_team_id = :team_id
              AND is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ),
        matchday_totals AS (
            SELECT
                matchday,
                SUM(points) AS matchday_points
            FROM team_fixtures
            GROUP BY matchday
        )
        SELECT
            matchday,
            matchday_points,
            SUM(matchday_points) OVER (
                ORDER BY matchday
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS cumulative_points
        FROM matchday_totals
        ORDER BY matchday
    """, {
        "league": league,
        "season": season,
        "team_id": team_id,
    })
