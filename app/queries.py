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
