from pathlib import Path
import re

import pandas as pd
from sqlalchemy import text

from src.db import engine


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data" / "processed" / "analytics"
SQL_OUTPUT = ROOT / "sql" / "analysis_queries.sql"

QUERIES = {

"Q01_league_season_overview": """
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS total_matches,
    COUNT(*) FILTER (WHERE is_finished) AS finished_matches,
    SUM(home_goals_ft + away_goals_ft) AS total_goals,
    ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS avg_goals_per_match,
    COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) AS home_wins,
    COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) AS draws,
    COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) AS away_wins
FROM fact_match
WHERE is_finished = TRUE
GROUP BY league_shortcut, season_start_year
ORDER BY season_start_year, league_shortcut
""",

"Q02_team_season_performance": """
WITH team_results AS (
    SELECT
        league_shortcut,
        season_start_year,
        home_team_id AS team_id,
        home_goals_ft AS goals_for,
        away_goals_ft AS goals_against,
        CASE
            WHEN home_goals_ft > away_goals_ft THEN 3
            WHEN home_goals_ft = away_goals_ft THEN 1
            ELSE 0
        END AS points,
        CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END AS wins,
        CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS draws,
        CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END AS losses
    FROM fact_match
    WHERE is_finished = TRUE

    UNION ALL

    SELECT
        league_shortcut,
        season_start_year,
        away_team_id AS team_id,
        away_goals_ft AS goals_for,
        home_goals_ft AS goals_against,
        CASE
            WHEN away_goals_ft > home_goals_ft THEN 3
            WHEN away_goals_ft = home_goals_ft THEN 1
            ELSE 0
        END AS points,
        CASE WHEN away_goals_ft > home_goals_ft THEN 1 ELSE 0 END AS wins,
        CASE WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END AS draws,
        CASE WHEN away_goals_ft < home_goals_ft THEN 1 ELSE 0 END AS losses
    FROM fact_match
    WHERE is_finished = TRUE
)
SELECT
    r.league_shortcut,
    r.season_start_year,
    r.team_id,
    t.team_name,
    COUNT(*) AS played,
    SUM(r.wins) AS wins,
    SUM(r.draws) AS draws,
    SUM(r.losses) AS losses,
    SUM(r.goals_for) AS goals_for,
    SUM(r.goals_against) AS goals_against,
    SUM(r.goals_for - r.goals_against) AS goal_difference,
    SUM(r.points) AS points
FROM team_results r
JOIN dim_team t ON t.team_id = r.team_id
GROUP BY
    r.league_shortcut, r.season_start_year, r.team_id, t.team_name
ORDER BY
    r.league_shortcut, r.season_start_year,
    points DESC, goal_difference DESC, goals_for DESC
""",

"Q03_home_advantage_by_season": """
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE home_goals_ft > away_goals_ft
        ) / COUNT(*), 2
    ) AS home_win_percentage,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE home_goals_ft = away_goals_ft
        ) / COUNT(*), 2
    ) AS draw_percentage,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE home_goals_ft < away_goals_ft
        ) / COUNT(*), 2
    ) AS away_win_percentage,
    ROUND(AVG(home_goals_ft), 2) AS avg_home_goals,
    ROUND(AVG(away_goals_ft), 2) AS avg_away_goals
FROM fact_match
WHERE is_finished = TRUE
GROUP BY league_shortcut, season_start_year
ORDER BY season_start_year, league_shortcut
""",

"Q04_goals_trend_by_season": """
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    SUM(home_goals_ft + away_goals_ft) AS total_goals,
    ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match,
    ROUND(AVG(home_goals_ft), 2) AS home_goals_per_match,
    ROUND(AVG(away_goals_ft), 2) AS away_goals_per_match
FROM fact_match
WHERE is_finished = TRUE
GROUP BY league_shortcut, season_start_year
ORDER BY season_start_year, league_shortcut
""",

"Q05_top_scorers": """
WITH scorer_totals AS (
    SELECT
        m.league_shortcut,
        m.season_start_year,
        g.scorer_id,
        g.scorer_name,
        COUNT(*) AS goals
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    WHERE m.is_finished = TRUE
      AND g.scorer_name IS NOT NULL
      AND TRIM(g.scorer_name) <> ''
      AND COALESCE(g.is_own_goal, FALSE) = FALSE
    GROUP BY
        m.league_shortcut, m.season_start_year,
        g.scorer_id, g.scorer_name
),
ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY league_shortcut, season_start_year
            ORDER BY goals DESC, scorer_name
        ) AS scorer_rank
    FROM scorer_totals
)
SELECT *
FROM ranked
WHERE scorer_rank <= 10
ORDER BY league_shortcut, season_start_year, scorer_rank
""",

"Q06_end_of_season_elo": """
WITH latest_ratings AS (
    SELECT DISTINCT ON (
        m.league_shortcut, m.season_start_year, e.team_id
    )
        m.league_shortcut,
        m.season_start_year,
        e.team_id,
        t.team_name,
        e.rating_after,
        m.kickoff_utc
    FROM elo_rating e
    JOIN fact_match m ON m.match_id = e.match_id
    JOIN dim_team t ON t.team_id = e.team_id
    ORDER BY
        m.league_shortcut,
        m.season_start_year,
        e.team_id,
        m.kickoff_utc DESC,
        m.match_id DESC
)
SELECT
    league_shortcut,
    season_start_year,
    team_id,
    team_name,
    rating_after AS end_of_season_elo
FROM latest_ratings
ORDER BY
    league_shortcut, season_start_year,
    end_of_season_elo DESC
""",

"Q07_average_elo_movement": """
SELECT
    m.league_shortcut,
    m.season_start_year,
    e.team_id,
    t.team_name,
    COUNT(*) AS matches_rated,
    ROUND(AVG(e.rating_before), 2) AS avg_pre_match_elo,
    ROUND(AVG(e.rating_after), 2) AS avg_post_match_elo,
    ROUND(AVG(e.rating_after - e.rating_before), 4) AS avg_rating_change,
    ROUND(SUM(e.rating_after - e.rating_before), 2) AS total_rating_change
FROM elo_rating e
JOIN fact_match m ON m.match_id = e.match_id
JOIN dim_team t ON t.team_id = e.team_id
GROUP BY
    m.league_shortcut, m.season_start_year,
    e.team_id, t.team_name
ORDER BY
    m.league_shortcut, m.season_start_year,
    total_rating_change DESC
""",

"Q08_monte_carlo_title_contenders": """
WITH ranked AS (
    SELECT
        s.league_shortcut,
        s.season_start_year,
        s.as_of_matchday,
        s.team_id,
        t.team_name,
        s.expected_points,
        s.p_title,
        s.p_top4,
        s.p_relegation,
        ROW_NUMBER() OVER (
            PARTITION BY
                s.league_shortcut,
                s.season_start_year,
                s.as_of_matchday
            ORDER BY s.p_title DESC, s.expected_points DESC
        ) AS title_rank
    FROM sim_results s
    JOIN dim_team t ON t.team_id = s.team_id
)
SELECT *
FROM ranked
WHERE title_rank <= 5
ORDER BY
    league_shortcut, season_start_year,
    as_of_matchday, title_rank
""",

"Q09_simulation_probability_summary": """
SELECT
    league_shortcut,
    season_start_year,
    as_of_matchday,
    COUNT(*) AS teams,
    SUM(n_sims) AS team_simulation_records,
    ROUND(SUM(p_title), 4) AS total_title_probability,
    ROUND(SUM(p_top4), 4) AS total_top4_probability,
    ROUND(SUM(p_relegation), 4) AS total_relegation_probability,
    ROUND(AVG(expected_points), 2) AS avg_expected_points
FROM sim_results
GROUP BY league_shortcut, season_start_year, as_of_matchday
ORDER BY season_start_year, league_shortcut, as_of_matchday
""",

"Q10_standings_reconciliation": """
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS teams_checked,
    COUNT(*) FILTER (WHERE points_diff = 0) AS points_matched,
    COUNT(*) FILTER (WHERE points_diff <> 0) AS points_mismatched,
    SUM(ABS(points_diff)) AS total_absolute_points_difference,
    COUNT(*) FILTER (
        WHERE standings_source = 'reconstructed_from_matches'
    ) AS reconstructed_records,
    COUNT(*) FILTER (
        WHERE standings_source = 'openligadb_api'
    ) AS api_records
FROM table_validation
GROUP BY league_shortcut, season_start_year
ORDER BY season_start_year, league_shortcut
""",

"Q19_goals_by_15_minute_bucket": """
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
    END AS minute_bucket,
    COUNT(*) AS recorded_goal_events
FROM fact_goal
GROUP BY 1
ORDER BY MIN(minute) NULLS LAST
""",

"Q20_halftime_lead_and_win_probability": """
WITH halftime AS (
    SELECT DISTINCT ON (g.match_id)
        g.match_id,
        g.score_home_after,
        g.score_away_after
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    WHERE m.is_finished = TRUE
      AND m.home_goals_ft IS NOT NULL
      AND m.away_goals_ft IS NOT NULL
      AND g.minute BETWEEN 1 AND 45
      AND g.score_home_after IS NOT NULL
      AND g.score_away_after IS NOT NULL
    ORDER BY g.match_id, g.minute DESC, g.goal_id DESC
),
leaders AS (
    SELECT
        m.match_id,
        CASE
            WHEN h.score_home_after > h.score_away_after THEN 'home'
            ELSE 'away'
        END AS leading_side,
        CASE
            WHEN h.score_home_after > h.score_away_after
                THEN m.home_goals_ft
            ELSE m.away_goals_ft
        END AS leader_final_goals,
        CASE
            WHEN h.score_home_after > h.score_away_after
                THEN m.away_goals_ft
            ELSE m.home_goals_ft
        END AS opponent_final_goals
    FROM halftime h
    JOIN fact_match m ON m.match_id = h.match_id
    WHERE h.score_home_after <> h.score_away_after
)
SELECT
    COUNT(*) AS matches_with_recorded_halftime_lead,
    COUNT(*) FILTER (
        WHERE leader_final_goals > opponent_final_goals
    ) AS leads_held_as_wins,
    COUNT(*) FILTER (
        WHERE leader_final_goals = opponent_final_goals
    ) AS leads_ended_as_draws,
    COUNT(*) FILTER (
        WHERE leader_final_goals < opponent_final_goals
    ) AS leads_turned_into_losses,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE leader_final_goals > opponent_final_goals
        ) / NULLIF(COUNT(*), 0), 2
    ) AS win_pct_when_leading_at_half
FROM leaders
""",

"Q21_biggest_two_goal_comebacks": """
WITH deficits AS (
    SELECT
        m.match_id,
        m.league_shortcut,
        m.season_start_year,
        m.matchday,
        m.home_team_id AS team_id,
        h.team_name,
        MAX(g.score_away_after - g.score_home_after) AS largest_deficit,
        m.home_goals_ft AS team_final_goals,
        m.away_goals_ft AS opponent_final_goals
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    JOIN dim_team h ON h.team_id = m.home_team_id
    WHERE m.is_finished = TRUE
      AND m.home_goals_ft > m.away_goals_ft
      AND g.score_home_after IS NOT NULL
      AND g.score_away_after IS NOT NULL
    GROUP BY
        m.match_id, m.league_shortcut, m.season_start_year, m.matchday,
        m.home_team_id, h.team_name, m.home_goals_ft, m.away_goals_ft

    UNION ALL

    SELECT
        m.match_id,
        m.league_shortcut,
        m.season_start_year,
        m.matchday,
        m.away_team_id AS team_id,
        a.team_name,
        MAX(g.score_home_after - g.score_away_after) AS largest_deficit,
        m.away_goals_ft AS team_final_goals,
        m.home_goals_ft AS opponent_final_goals
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    JOIN dim_team a ON a.team_id = m.away_team_id
    WHERE m.is_finished = TRUE
      AND m.away_goals_ft > m.home_goals_ft
      AND g.score_home_after IS NOT NULL
      AND g.score_away_after IS NOT NULL
    GROUP BY
        m.match_id, m.league_shortcut, m.season_start_year, m.matchday,
        m.away_team_id, a.team_name, m.away_goals_ft, m.home_goals_ft
)
SELECT *
FROM deficits
WHERE largest_deficit >= 2
ORDER BY largest_deficit DESC, season_start_year, match_id
""",

"Q22_late_goals_changing_final_result": """
WITH event_changes AS (
    SELECT
        m.match_id,
        m.league_shortcut,
        m.season_start_year,
        m.matchday,
        g.goal_id,
        g.minute,
        g.scorer_name,
        g.score_home_after,
        g.score_away_after,
        LAG(g.score_home_after, 1, 0) OVER (
            PARTITION BY m.match_id ORDER BY g.minute, g.goal_id
        ) AS home_before,
        LAG(g.score_away_after, 1, 0) OVER (
            PARTITION BY m.match_id ORDER BY g.minute, g.goal_id
        ) AS away_before,
        m.home_goals_ft,
        m.away_goals_ft,
        h.team_name AS home_team,
        a.team_name AS away_team
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    JOIN dim_team h ON h.team_id = m.home_team_id
    JOIN dim_team a ON a.team_id = m.away_team_id
    WHERE m.is_finished = TRUE
      AND g.minute IS NOT NULL
      AND g.score_home_after IS NOT NULL
      AND g.score_away_after IS NOT NULL
)
SELECT *
FROM event_changes
WHERE minute > 85
  AND SIGN(score_home_after - score_away_after)
        <> SIGN(home_before - away_before)
  AND SIGN(score_home_after - score_away_after)
        = SIGN(home_goals_ft - away_goals_ft)
ORDER BY season_start_year, match_id, minute
""",

"Q23_attendance_by_stadium_and_home_points_correlation": """
SELECT
    v.venue_id,
    v.stadium,
    v.city,
    COUNT(*) FILTER (WHERE m.attendance IS NOT NULL) AS reported_matches,
    ROUND(AVG(m.attendance) FILTER (WHERE m.attendance IS NOT NULL), 0)
        AS average_attendance,
    CORR(
        m.attendance::double precision,
        CASE
            WHEN m.home_goals_ft > m.away_goals_ft THEN 3.0
            WHEN m.home_goals_ft = m.away_goals_ft THEN 1.0
            ELSE 0.0
        END
    ) AS attendance_home_points_correlation
FROM fact_match m
LEFT JOIN dim_venue v ON v.venue_id = m.venue_id
WHERE m.is_finished = TRUE
  AND m.home_goals_ft IS NOT NULL
  AND m.away_goals_ft IS NOT NULL
GROUP BY v.venue_id, v.stadium, v.city
ORDER BY reported_matches DESC, v.stadium
""",

"Q24_highest_goal_matchday": """
WITH matchday_goals AS (
    SELECT
        league_shortcut,
        season_start_year,
        matchday,
        COUNT(*) AS matches,
        SUM(home_goals_ft + away_goals_ft) AS total_goals
    FROM fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
    GROUP BY league_shortcut, season_start_year, matchday
),
ranked AS (
    SELECT *,
        RANK() OVER (ORDER BY total_goals DESC) AS goal_rank
    FROM matchday_goals
)
SELECT *
FROM ranked
WHERE goal_rank = 1
ORDER BY season_start_year, league_shortcut
""",

"Q25_official_standings_mismatch_details": """
SELECT
    v.league_shortcut,
    v.season_start_year,
    v.team_id,
    t.team_name,
    v.official_points,
    v.computed_points,
    v.points_diff,
    v.official_matches,
    v.official_won,
    v.official_draw,
    v.official_lost,
    v.official_goals_for,
    v.official_goals_against,
    v.standings_source,
    v.source_note,
    CASE
        WHEN v.official_matches <> 34 THEN 'Official table has non-34 match count'
        WHEN v.standings_source = 'reconstructed_from_matches'
            THEN 'Reconstructed validation row; official API comparison unavailable'
        ELSE 'Official/API versus match-derived standings differ; inspect source note'
    END AS exception_reason
FROM table_validation v
JOIN dim_team t ON t.team_id = v.team_id
WHERE v.points_diff <> 0
ORDER BY v.league_shortcut, v.season_start_year, v.points_diff DESC
""",

"Q26_goal_event_scoreboard_reconciliation": """
WITH per_match AS (
    SELECT
        m.league_shortcut,
        m.season_start_year,
        m.match_id,
        m.home_goals_ft + m.away_goals_ft AS scoreboard_goals,
        COUNT(g.goal_id) AS recorded_goal_events
    FROM fact_match m
    LEFT JOIN fact_goal g ON g.match_id = m.match_id
    WHERE m.is_finished = TRUE
      AND m.home_goals_ft IS NOT NULL
      AND m.away_goals_ft IS NOT NULL
    GROUP BY
        m.league_shortcut, m.season_start_year, m.match_id,
        m.home_goals_ft, m.away_goals_ft
)
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS finished_scored_matches,
    COUNT(*) FILTER (
        WHERE scoreboard_goals <> recorded_goal_events
    ) AS mismatched_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE scoreboard_goals <> recorded_goal_events
        ) / NULLIF(COUNT(*), 0), 2
    ) AS mismatch_percentage,
    SUM(scoreboard_goals) AS scoreboard_goals,
    SUM(recorded_goal_events) AS recorded_goal_events,
    SUM(scoreboard_goals - recorded_goal_events) AS net_missing_events,
    SUM(ABS(scoreboard_goals - recorded_goal_events)) AS absolute_event_gap
FROM per_match
GROUP BY league_shortcut, season_start_year
ORDER BY season_start_year, league_shortcut
""",

"Q27_team_rolling_last_five_match_points": """
WITH team_matches AS (
    SELECT
        match_id, league_shortcut, season_start_year, kickoff_utc,
        home_team_id AS team_id,
        CASE WHEN home_goals_ft > away_goals_ft THEN 3
             WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS points
    FROM fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
    UNION ALL
    SELECT
        match_id, league_shortcut, season_start_year, kickoff_utc,
        away_team_id AS team_id,
        CASE WHEN away_goals_ft > home_goals_ft THEN 3
             WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END AS points
    FROM fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
),
rolling AS (
    SELECT *,
        SUM(points) OVER (
            PARTITION BY team_id
            ORDER BY kickoff_utc, match_id
            ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
        ) AS last_five_points,
        COUNT(*) OVER (
            PARTITION BY team_id
            ORDER BY kickoff_utc, match_id
            ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
        ) AS matches_in_window
    FROM team_matches
)
SELECT
    r.league_shortcut, r.season_start_year, r.kickoff_utc,
    t.team_name, r.match_id, r.matches_in_window, r.last_five_points
FROM rolling r
JOIN dim_team t ON t.team_id = r.team_id
ORDER BY r.team_id, r.kickoff_utc, r.match_id
""",

"Q28_promoted_club_first_bl1_season_and_pre_promotion_elo": """
WITH promoted AS (
    SELECT DISTINCT
        current.season_start_year,
        current.home_team_id AS team_id
    FROM fact_match current
    WHERE current.league_shortcut = 'bl1'
      AND current.is_finished = TRUE
      AND EXISTS (
          SELECT 1
          FROM fact_match previous
          WHERE previous.league_shortcut = 'bl2'
            AND previous.season_start_year = current.season_start_year - 1
            AND (
                previous.home_team_id = current.home_team_id
                OR previous.away_team_id = current.home_team_id
            )
      )
    UNION
    SELECT DISTINCT
        current.season_start_year,
        current.away_team_id AS team_id
    FROM fact_match current
    WHERE current.league_shortcut = 'bl1'
      AND current.is_finished = TRUE
      AND EXISTS (
          SELECT 1
          FROM fact_match previous
          WHERE previous.league_shortcut = 'bl2'
            AND previous.season_start_year = current.season_start_year - 1
            AND (
                previous.home_team_id = current.away_team_id
                OR previous.away_team_id = current.away_team_id
            )
      )
),
first_match AS (
    SELECT
        p.season_start_year, p.team_id, m.match_id, m.kickoff_utc,
        ROW_NUMBER() OVER (
            PARTITION BY p.season_start_year, p.team_id
            ORDER BY m.kickoff_utc, m.match_id
        ) AS match_rank
    FROM promoted p
    JOIN fact_match m
      ON m.league_shortcut = 'bl1'
     AND m.season_start_year = p.season_start_year
     AND (m.home_team_id = p.team_id OR m.away_team_id = p.team_id)
     AND m.is_finished = TRUE
),
points AS (
    SELECT
        p.season_start_year, p.team_id,
        SUM(CASE
            WHEN m.home_team_id = p.team_id AND m.home_goals_ft > m.away_goals_ft THEN 3
            WHEN m.away_team_id = p.team_id AND m.away_goals_ft > m.home_goals_ft THEN 3
            WHEN m.home_goals_ft = m.away_goals_ft THEN 1
            ELSE 0
        END) AS first_bl1_season_points
    FROM promoted p
    JOIN fact_match m
      ON m.league_shortcut = 'bl1'
     AND m.season_start_year = p.season_start_year
     AND (m.home_team_id = p.team_id OR m.away_team_id = p.team_id)
     AND m.is_finished = TRUE
    GROUP BY p.season_start_year, p.team_id
)
SELECT
    p.season_start_year,
    t.team_name,
    points.first_bl1_season_points,
    first_match.kickoff_utc AS first_bl1_match_utc,
    e.rating_before AS elo_before_first_bl1_match
FROM promoted p
JOIN points ON points.season_start_year = p.season_start_year
           AND points.team_id = p.team_id
JOIN first_match
  ON first_match.season_start_year = p.season_start_year
 AND first_match.team_id = p.team_id
 AND first_match.match_rank = 1
JOIN dim_team t ON t.team_id = p.team_id
LEFT JOIN elo_rating e
  ON e.match_id = first_match.match_id
 AND e.team_id = p.team_id
ORDER BY p.season_start_year, t.team_name
""",

"Q29_top_ten_elo_ratings_with_match_date": """
SELECT
    e.rating_after,
    e.rating_before,
    t.team_name,
    m.league_shortcut,
    m.season_start_year,
    m.kickoff_utc,
    m.match_id
FROM elo_rating e
JOIN fact_match m ON m.match_id = e.match_id
JOIN dim_team t ON t.team_id = e.team_id
ORDER BY e.rating_after DESC, m.kickoff_utc
LIMIT 10
""",

"Q30_test_season_elo_favourite_win_share": """
SELECT
    league_shortcut,
    COUNT(*) AS test_matches,
    COUNT(*) FILTER (
        WHERE
            (elo_p_home > elo_p_draw AND elo_p_home > elo_p_away
                AND actual_outcome = 'home')
            OR (elo_p_draw > elo_p_home AND elo_p_draw > elo_p_away
                AND actual_outcome = 'draw')
            OR (elo_p_away > elo_p_home AND elo_p_away > elo_p_draw
                AND actual_outcome = 'away')
    ) AS favourite_wins,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE
                (elo_p_home > elo_p_draw AND elo_p_home > elo_p_away
                    AND actual_outcome = 'home')
                OR (elo_p_draw > elo_p_home AND elo_p_draw > elo_p_away
                    AND actual_outcome = 'draw')
                OR (elo_p_away > elo_p_home AND elo_p_away > elo_p_draw
                    AND actual_outcome = 'away')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS favourite_win_percentage
FROM model_prediction_eval
WHERE season_start_year BETWEEN 2019 AND 2025
GROUP BY league_shortcut
ORDER BY league_shortcut
"""
}

EXTENDED_SQL = ROOT / "sql" / "05_analysis_queries.sql"


def load_extended_queries():
    source = EXTENDED_SQL.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^-- (Q\d{2}_[^\r\n]+)\s*$", source)
    queries = {}

    for index in range(1, len(sections), 2):
        name = sections[index].strip()
        query = sections[index + 1].strip()
        if query.endswith(";"):
            query = query[:-1].rstrip()
        if not query:
            raise ValueError(f"Analytical query {name} is empty.")
        queries[name] = query

    expected = {f"Q{number:02d}" for number in range(11, 19)}
    actual = {name[:3] for name in queries}
    if actual != expected:
        raise ValueError(
            f"Expected Q11-Q18 in {EXTENDED_SQL}; found {sorted(actual)}."
        )

    return queries


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    extended_queries = load_extended_queries()
    extra_queries = {
        name: query
        for name, query in QUERIES.items()
        if name[:3] >= "Q19"
    }
    base_queries = {
        name: query
        for name, query in QUERIES.items()
        if name.startswith("Q") and name[:3] <= "Q18"
        and not name.startswith("Q19")
    }
    queries = {**base_queries, **extended_queries, **extra_queries}

    # Save all analytical SQL in one documented SQL file.
    sql_parts = [
        "-- BUNDESLIGA MATCH INTELLIGENCE: ANALYTICAL QUERIES",
        "-- Generated by src.analytics.run_sql_analysis"
    ]

    for name, query in queries.items():
        sql_parts.append(f"\n-- {name}\n{query.strip()};")

    SQL_OUTPUT.write_text(
        "\n".join(sql_parts) + "\n",
        encoding="utf-8"
    )

    print("\n========== SQL ANALYTICS EXECUTION ==========")

    summary = []

    with engine.connect() as conn:

        for name, query in queries.items():

            df = pd.read_sql_query(text(query), conn)

            output_path = OUTPUT_DIR / f"{name}.csv"
            df.to_csv(output_path, index=False)

            summary.append({
                "query": name,
                "rows": len(df),
                "columns": len(df.columns),
                "file": output_path.name
            })

            print(
                f"PASS: {name:<38} "
                f"Rows: {len(df):>5,} | "
                f"Columns: {len(df.columns)}"
            )

    summary_df = pd.DataFrame(summary)
    summary_path = OUTPUT_DIR / "analytics_execution_summary.csv"
    summary_df.to_csv(summary_path, index=False)

    if len(summary_df) != len(queries):
        raise ValueError("Not all analytical queries were executed.")

    print("\n========== FINAL SUMMARY ==========")
    print(f"Queries executed: {len(summary_df)}")
    print(f"SQL file: {SQL_OUTPUT}")
    print(f"CSV folder: {OUTPUT_DIR}")
    print(f"Summary: {summary_path}")
    print("ALL SQL ANALYTICS QUERIES EXECUTED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
