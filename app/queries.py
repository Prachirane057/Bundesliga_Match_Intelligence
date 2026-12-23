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

# ============================================================
# MATCH CENTRE QUERIES
# ============================================================

def get_match_centre_matchdays(league, season):
    return read_query("""
        SELECT DISTINCT matchday
        FROM fact_match
        WHERE league_shortcut = :league
          AND season_start_year = :season
          AND is_finished = TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY matchday
    """, {"league": league, "season": season})


def get_match_centre_teams(league, season):
    return read_query("""
        SELECT t.team_id, t.team_name
        FROM table_validation v
        JOIN dim_team t ON t.team_id = v.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
        ORDER BY t.team_name
    """, {"league": league, "season": season})


def get_match_centre_metrics(league, season, matchday=None, team_id=None):
    return read_query("""
        SELECT
            COUNT(*) AS matches,
            COALESCE(SUM(m.home_goals_ft + m.away_goals_ft), 0) AS goals,
            COALESCE(
                ROUND(
                    AVG(m.home_goals_ft + m.away_goals_ft)::numeric, 2
                ), 0
            ) AS goals_per_match,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft > m.away_goals_ft
            ) AS home_wins,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft = m.away_goals_ft
            ) AS draws,
            COUNT(*) FILTER (
                WHERE m.home_goals_ft < m.away_goals_ft
            ) AS away_wins,
            COALESCE(
                ROUND(
                    100.0 * COUNT(*) FILTER (
                        WHERE m.home_goals_ft > m.away_goals_ft
                    ) / NULLIF(COUNT(*), 0), 1
                ), 0
            ) AS home_win_pct
        FROM fact_match m
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
          AND (:matchday IS NULL OR m.matchday = :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    }).iloc[0]


def get_match_centre_matches(league, season, matchday=None, team_id=None):
    return read_query("""
        SELECT
            m.match_id,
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
            END AS result,
            COALESCE(v.stadium, 'Venue not recorded') AS stadium,
            COALESCE(v.city, '') AS city
        FROM fact_match m
        JOIN dim_team h ON h.team_id = m.home_team_id
        JOIN dim_team a ON a.team_id = m.away_team_id
        LEFT JOIN dim_venue v ON v.venue_id = m.venue_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL
          AND (:matchday IS NULL OR m.matchday = :matchday)
          AND (
              :team_id IS NULL
              OR m.home_team_id = :team_id
              OR m.away_team_id = :team_id
          )
        ORDER BY m.kickoff_utc DESC, m.match_id DESC
    """, {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
    })


def get_match_goal_timeline(match_id):
    return read_query("""
        SELECT
            g.goal_id,
            g.minute,
            g.scorer_name,
            g.scoring_team_id,
            scoring_team.team_name AS scoring_team,
            CASE
                WHEN g.scoring_team_id = m.home_team_id THEN 'Home'
                WHEN g.scoring_team_id = m.away_team_id THEN 'Away'
                ELSE 'Unknown'
            END AS scoring_side,
            g.score_home_after,
            g.score_away_after,
            g.is_penalty,
            g.is_own_goal,
            g.is_overtime,
            g.comment
        FROM fact_goal g
        JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team scoring_team
            ON scoring_team.team_id = g.scoring_team_id
        WHERE g.match_id = :match_id
        ORDER BY g.minute NULLS LAST, g.goal_id
    """, {"match_id": match_id})


def get_elo_rankings(league, season):
    return read_query("""
        WITH season_ratings AS (
            SELECT
                e.team_id,
                t.team_name,
                t.short_name,
                e.rating_after,
                f.match_id,
                f.kickoff_utc,
                f.matchday,
                ROW_NUMBER() OVER (
                    PARTITION BY e.team_id
                    ORDER BY f.kickoff_utc DESC, f.match_id DESC
                ) AS latest_record
            FROM elo_rating e
            INNER JOIN fact_match f
                ON e.match_id = f.match_id
            INNER JOIN dim_team t
                ON e.team_id = t.team_id
            WHERE f.league_shortcut = :league
              AND f.season_start_year = :season
              AND f.is_finished = TRUE
        ),
        latest_ratings AS (
            SELECT *
            FROM season_ratings
            WHERE latest_record = 1
        )
        SELECT
            RANK() OVER (ORDER BY rating_after DESC) AS ranking,
            team_id,
            team_name,
            short_name,
            ROUND(rating_after::numeric, 2) AS elo_rating,
            match_id AS latest_match_id,
            kickoff_utc AS latest_match_date,
            matchday AS latest_matchday
        FROM latest_ratings
        ORDER BY elo_rating DESC, team_name
    """, {
        "league": league,
        "season": season
    })


def get_elo_history(league, season, team_id):
    return read_query("""
        SELECT
            f.match_id,
            f.matchday,
            f.kickoff_utc,
            e.rating_before,
            e.rating_after,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN away.team_name
                ELSE home.team_name
            END AS opponent,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN f.home_goals_ft
                ELSE f.away_goals_ft
            END AS goals_for,
            CASE
                WHEN f.home_team_id = e.team_id
                THEN f.away_goals_ft
                ELSE f.home_goals_ft
            END AS goals_against
        FROM elo_rating e
        INNER JOIN fact_match f
            ON e.match_id = f.match_id
        INNER JOIN dim_team home
            ON f.home_team_id = home.team_id
        INNER JOIN dim_team away
            ON f.away_team_id = away.team_id
        WHERE f.league_shortcut = :league
          AND f.season_start_year = :season
          AND f.is_finished = TRUE
          AND e.team_id = :team_id
        ORDER BY f.kickoff_utc, f.match_id
    """, {
        "league": league,
        "season": season,
        "team_id": team_id
    })



def get_simulation_snapshots(league, season):
    return read_query("""
        SELECT
            as_of_matchday,
            MAX(run_at) AS run_at,
            MAX(n_sims) AS n_sims,
            COUNT(DISTINCT team_id) AS team_count
        FROM sim_results
        WHERE league_shortcut = :league
          AND season_start_year = :season
        GROUP BY as_of_matchday
        ORDER BY as_of_matchday
    """, {
        "league": league,
        "season": season
    })


def get_season_simulation(league, season, matchday):
    return read_query("""
        SELECT
            s.team_id,
            t.team_name,
            t.short_name,
            s.expected_points,
            s.p_title,
            s.p_top4,
            s.p_relegation,
            s.n_sims,
            s.run_at
        FROM sim_results s
        INNER JOIN dim_team t
            ON s.team_id = t.team_id
        WHERE s.league_shortcut = :league
          AND s.season_start_year = :season
          AND s.as_of_matchday = :matchday
        ORDER BY
            s.p_title DESC,
            s.expected_points DESC,
            t.team_name
    """, {
        "league": league,
        "season": season,
        "matchday": matchday
    })


def get_goal_overview(league, season):
    return read_query("""
        WITH match_scope AS (
            SELECT match_id, home_team_id, away_team_id
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
        ),
        goal_scope AS (
            SELECT g.*, m.home_team_id, m.away_team_id
            FROM fact_goal g
            INNER JOIN match_scope m ON m.match_id = g.match_id
        )
        SELECT
            (SELECT COUNT(*) FROM match_scope) AS matches,
            COUNT(*) AS total_goals,
            ROUND(
                COUNT(*)::numeric /
                NULLIF((SELECT COUNT(*) FROM match_scope), 0), 2
            ) AS goals_per_match,
            COUNT(*) FILTER (
                WHERE minute BETWEEN 1 AND 45 AND COALESCE(is_overtime, FALSE) = FALSE
            ) AS first_half_goals,
            COUNT(*) FILTER (
                WHERE minute > 45 AND COALESCE(is_overtime, FALSE) = FALSE
            ) AS second_half_goals,
            COUNT(*) FILTER (WHERE is_penalty = TRUE) AS penalty_goals,
            COUNT(*) FILTER (WHERE is_own_goal = TRUE) AS own_goals,
            COUNT(*) FILTER (WHERE is_overtime = TRUE) AS extra_time_goals,
            COUNT(*) FILTER (
                WHERE scoring_team_id = home_team_id
            ) AS home_goals,
            COUNT(*) FILTER (
                WHERE scoring_team_id = away_team_id
            ) AS away_goals
        FROM goal_scope
    """, {"league": league, "season": season})


def get_goal_timing(league, season):
    return read_query("""
        SELECT
            CASE
                WHEN minute BETWEEN 1 AND 15 THEN '01-15'
                WHEN minute BETWEEN 16 AND 30 THEN '16-30'
                WHEN minute BETWEEN 31 AND 45 THEN '31-45'
                WHEN minute BETWEEN 46 AND 60 THEN '46-60'
                WHEN minute BETWEEN 61 AND 75 THEN '61-75'
                WHEN minute BETWEEN 76 AND 90 THEN '76-90'
                WHEN minute > 90 THEN '90+'
                ELSE 'Unknown'
            END AS time_period,
            COUNT(*) AS goals
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
        GROUP BY 1
        ORDER BY MIN(minute)
    """, {"league": league, "season": season})


def get_top_scorers(league, season):
    return read_query("""
        SELECT
            COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown scorer')
                AS scorer_name,
            t.team_name,
            COUNT(*) AS goals,
            COUNT(*) FILTER (WHERE g.is_penalty = TRUE) AS penalties,
            COUNT(*) FILTER (WHERE g.is_own_goal = TRUE) AS own_goals
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team t ON t.team_id = g.scoring_team_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
          AND g.scorer_name IS NOT NULL
          AND TRIM(g.scorer_name) <> ''
          AND COALESCE(g.is_own_goal, FALSE) = FALSE
        GROUP BY
            COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown scorer'),
            t.team_name
        ORDER BY goals DESC, scorer_name
        LIMIT 15
    """, {"league": league, "season": season})


def get_team_goal_stats(league, season):
    return read_query("""
        WITH team_matches AS (
            SELECT
                home_team_id AS team_id,
                home_goals_ft AS goals_for,
                away_goals_ft AS goals_against
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE

            UNION ALL

            SELECT
                away_team_id AS team_id,
                away_goals_ft AS goals_for,
                home_goals_ft AS goals_against
            FROM fact_match
            WHERE league_shortcut = :league
              AND season_start_year = :season
              AND is_finished = TRUE
        )
        SELECT
            t.team_name,
            COALESCE(SUM(tm.goals_for), 0) AS goals_scored,
            COALESCE(SUM(tm.goals_against), 0) AS goals_conceded,
            COUNT(tm.team_id) AS matches_played,
            ROUND(
                COALESCE(SUM(tm.goals_for), 0)::numeric /
                NULLIF(COUNT(tm.team_id), 0), 2
            ) AS scoring_rate
        FROM dim_team t
        INNER JOIN team_matches tm ON tm.team_id = t.team_id
        GROUP BY t.team_id, t.team_name
        ORDER BY goals_scored DESC, t.team_name
    """, {"league": league, "season": season})


def get_goal_records(league, season):
    return read_query("""
        SELECT
            m.matchday,
            m.kickoff_utc,
            g.minute,
            g.scorer_name,
            COALESCE(t.team_name, 'Unknown team') AS scoring_team,
            h.team_name AS home_team,
            a.team_name AS away_team,
            m.home_goals_ft,
            m.away_goals_ft,
            g.score_home_after,
            g.score_away_after,
            COALESCE(g.is_penalty, FALSE) AS is_penalty,
            COALESCE(g.is_own_goal, FALSE) AS is_own_goal,
            COALESCE(g.is_overtime, FALSE) AS is_overtime
        FROM fact_goal g
        INNER JOIN fact_match m ON m.match_id = g.match_id
        LEFT JOIN dim_team t ON t.team_id = g.scoring_team_id
        INNER JOIN dim_team h ON h.team_id = m.home_team_id
        INNER JOIN dim_team a ON a.team_id = m.away_team_id
        WHERE m.league_shortcut = :league
          AND m.season_start_year = :season
          AND m.is_finished = TRUE
        ORDER BY m.kickoff_utc DESC, g.minute DESC NULLS LAST, g.goal_id DESC
    """, {"league": league, "season": season})


# ============================================================
# MODEL & DATA QUALITY
# ============================================================

def get_dq_summary():
    return read_query("""
        WITH latest_run AS (
            SELECT run_id, MAX(checked_at) AS checked_at
            FROM dq_results
            GROUP BY run_id
            ORDER BY MAX(checked_at) DESC
            LIMIT 1
        )
        SELECT
            COUNT(d.check_id) AS latest_checks,
            COUNT(d.check_id) FILTER (WHERE d.passed = TRUE) AS passed,
            COUNT(d.check_id) FILTER (WHERE d.passed = FALSE) AS failed,
            COUNT(d.check_id) FILTER (
                WHERE d.severity ILIKE 'ERROR'
            ) AS error_checks,
            COUNT(d.check_id) FILTER (
                WHERE d.severity ILIKE 'WARN'
            ) AS warning_checks,
            (SELECT COUNT(DISTINCT run_id) FROM dq_results) AS total_runs,
            MAX(d.checked_at) AS last_checked
        FROM latest_run r
        LEFT JOIN dq_results d ON d.run_id = r.run_id
    """)


def get_latest_dq_results():
    return read_query("""
        WITH latest_run AS (
            SELECT run_id
            FROM dq_results
            GROUP BY run_id
            ORDER BY MAX(checked_at) DESC
            LIMIT 1
        )
        SELECT
            rule_name,
            table_name,
            severity,
            passed,
            failed_rows,
            checked_at
        FROM dq_results
        WHERE run_id = (SELECT run_id FROM latest_run)
        ORDER BY
            CASE
                WHEN passed = FALSE THEN 0
                WHEN severity ILIKE 'ERROR' THEN 1
                WHEN severity ILIKE 'WARN' THEN 2
                ELSE 3
            END,
            rule_name
    """)


def get_etl_summary():
    return read_query("""
        SELECT
            COUNT(*) AS total_runs,
            COUNT(*) FILTER (
                WHERE UPPER(status) = 'SUCCESS'
            ) AS successful_runs,
            COUNT(*) FILTER (
                WHERE UPPER(status) <> 'SUCCESS'
            ) AS unsuccessful_runs,
            (
                SELECT status
                FROM etl_run_log
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_status,
            (
                SELECT pipeline_step
                FROM etl_run_log
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_step,
            (
                SELECT started_at
                FROM etl_run_log
                ORDER BY started_at DESC
                LIMIT 1
            ) AS latest_started,
            MAX(finished_at) AS last_finished
        FROM etl_run_log
    """)


def get_etl_history():
    return read_query("""
        SELECT
            pipeline_step,
            status,
            rows_extracted,
            rows_loaded,
            started_at,
            finished_at,
            error_message
        FROM etl_run_log
        ORDER BY started_at DESC
        LIMIT 25
    """)


def get_data_inventory():
    return read_query("""
        SELECT 'fact_match' AS table_name, COUNT(*) AS records FROM fact_match
        UNION ALL SELECT 'fact_goal', COUNT(*) FROM fact_goal
        UNION ALL SELECT 'dim_team', COUNT(*) FROM dim_team
        UNION ALL SELECT 'dim_league', COUNT(*) FROM dim_league
        UNION ALL SELECT 'dim_venue', COUNT(*) FROM dim_venue
        UNION ALL SELECT 'elo_rating', COUNT(*) FROM elo_rating
        UNION ALL SELECT 'sim_results', COUNT(*) FROM sim_results
        UNION ALL SELECT 'table_validation', COUNT(*) FROM table_validation
        UNION ALL SELECT 'dq_results', COUNT(*) FROM dq_results
        UNION ALL SELECT 'etl_run_log', COUNT(*) FROM etl_run_log
        UNION ALL SELECT 'rejected_goal', COUNT(*) FROM rejected_goal
        ORDER BY records DESC
    """)


def get_rejected_goal_records():
    return read_query("""
        SELECT
            goal_id,
            match_id,
            source_file,
            reason,
            raw_goal
        FROM rejected_goal
        ORDER BY match_id, goal_id
    """)


def get_standings_quality(league, season):
    return read_query("""
        SELECT
            COUNT(*) AS teams_checked,
            COUNT(*) FILTER (
                WHERE points_diff = 0
            ) AS points_matched,
            COUNT(*) FILTER (
                WHERE points_diff <> 0
            ) AS points_mismatched,
            COUNT(*) FILTER (
                WHERE points_diff = 0
                  AND official_goals_for = computed_goals_for
                  AND official_goals_against = computed_goals_against
                  AND official_won = computed_won
                  AND official_draw = computed_draw
                  AND official_lost = computed_lost
            ) AS fully_reconciled,
            MAX(ABS(points_diff)) AS max_points_difference
        FROM table_validation
        WHERE league_shortcut = :league
          AND season_start_year = :season
    """, {"league": league, "season": season})


def get_standings_quality_issues(league, season):
    return read_query("""
        SELECT
            t.team_name,
            v.official_points,
            v.computed_points,
            v.points_diff,
            v.official_goals_for,
            v.computed_goals_for,
            v.official_goals_against,
            v.computed_goals_against,
            v.official_won,
            v.computed_won,
            v.official_draw,
            v.computed_draw,
            v.official_lost,
            v.computed_lost,
            v.standings_source
        FROM table_validation v
        INNER JOIN dim_team t ON t.team_id = v.team_id
        WHERE v.league_shortcut = :league
          AND v.season_start_year = :season
          AND (
              v.points_diff <> 0
              OR v.official_goals_for IS DISTINCT FROM v.computed_goals_for
              OR v.official_goals_against IS DISTINCT FROM v.computed_goals_against
              OR v.official_won IS DISTINCT FROM v.computed_won
              OR v.official_draw IS DISTINCT FROM v.computed_draw
              OR v.official_lost IS DISTINCT FROM v.computed_lost
          )
        ORDER BY ABS(v.points_diff) DESC, t.team_name
    """, {"league": league, "season": season})
