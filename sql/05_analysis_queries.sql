-- BUNDESLIGA MATCH INTELLIGENCE: EXTENDED ANALYTICAL QUERIES (Q11-Q18)
-- Companion to sql/analysis_queries.sql (Q01-Q10).
-- Literal filter values are examples; replace them to analyse another scope.

-- Q11_time_machine_standings
-- Standings as of a chosen matchday, rebuilt only from finished matches.
WITH team_results AS (
    SELECT
        home_team_id AS team_id,
        CASE WHEN home_goals_ft > away_goals_ft THEN 3
             WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS points,
        CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END AS wins,
        CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS draws,
        CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END AS losses,
        home_goals_ft AS goals_for,
        away_goals_ft AS goals_against
    FROM fact_match
    WHERE league_shortcut = 'bl1'
      AND season_start_year = 2024
      AND matchday <= 10
      AND is_finished = TRUE
      AND home_team_id IS NOT NULL

    UNION ALL

    SELECT
        away_team_id AS team_id,
        CASE WHEN away_goals_ft > home_goals_ft THEN 3
             WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END AS points,
        CASE WHEN away_goals_ft > home_goals_ft THEN 1 ELSE 0 END AS wins,
        CASE WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END AS draws,
        CASE WHEN away_goals_ft < home_goals_ft THEN 1 ELSE 0 END AS losses,
        away_goals_ft AS goals_for,
        home_goals_ft AS goals_against
    FROM fact_match
    WHERE league_shortcut = 'bl1'
      AND season_start_year = 2024
      AND matchday <= 10
      AND is_finished = TRUE
      AND away_team_id IS NOT NULL
),
totals AS (
    SELECT
        r.team_id,
        t.team_name,
        COUNT(*) AS played,
        SUM(r.wins) AS won,
        SUM(r.draws) AS drawn,
        SUM(r.losses) AS lost,
        SUM(r.goals_for) AS goals_for,
        SUM(r.goals_against) AS goals_against,
        SUM(r.goals_for - r.goals_against) AS goal_difference,
        SUM(r.points) AS points
    FROM team_results r
    JOIN dim_team t ON t.team_id = r.team_id
    GROUP BY r.team_id, t.team_name
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY points DESC, goal_difference DESC, goals_for DESC, team_name
    ) AS position,
    team_name, played, won, drawn, lost,
    goals_for, goals_against, goal_difference, points
FROM totals
ORDER BY position;

-- Q12_points_progression_by_matchday
-- Cumulative points for every team across the season (title-race trajectory).
WITH team_matchdays AS (
    SELECT
        m.matchday,
        m.home_team_id AS team_id,
        CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 3
             WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END AS points
    FROM fact_match m
    WHERE m.league_shortcut = 'bl1'
      AND m.season_start_year = 2024
      AND m.is_finished = TRUE
      AND m.home_team_id IS NOT NULL

    UNION ALL

    SELECT
        m.matchday,
        m.away_team_id AS team_id,
        CASE WHEN m.away_goals_ft > m.home_goals_ft THEN 3
             WHEN m.away_goals_ft = m.home_goals_ft THEN 1 ELSE 0 END AS points
    FROM fact_match m
    WHERE m.league_shortcut = 'bl1'
      AND m.season_start_year = 2024
      AND m.is_finished = TRUE
      AND m.away_team_id IS NOT NULL
)
SELECT
    tm.matchday,
    tm.team_id,
    t.team_name,
    SUM(tm.points) OVER (
        PARTITION BY tm.team_id
        ORDER BY tm.matchday
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_points
FROM team_matchdays tm
JOIN dim_team t ON t.team_id = tm.team_id
ORDER BY tm.matchday, t.team_name;

-- Q13_team_career_record_and_longest_unbeaten_streak
WITH results AS (
    SELECT
        kickoff_utc, match_id,
        CASE
            WHEN home_team_id = 40 AND home_goals_ft > away_goals_ft THEN 'W'
            WHEN away_team_id = 40 AND away_goals_ft > home_goals_ft THEN 'W'
            WHEN home_goals_ft = away_goals_ft THEN 'D'
            ELSE 'L'
        END AS outcome
    FROM fact_match
    WHERE is_finished = TRUE
      AND (home_team_id = 40 OR away_team_id = 40)
),
flagged AS (
    SELECT
        outcome,
        SUM(CASE WHEN outcome = 'L' THEN 1 ELSE 0 END) OVER (
            ORDER BY kickoff_utc, match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS loss_group
    FROM results
),
streaks AS (
    SELECT loss_group, COUNT(*) AS streak_len
    FROM flagged
    WHERE outcome <> 'L'
    GROUP BY loss_group
)
SELECT
    (SELECT COUNT(*) FROM results WHERE outcome = 'W') AS career_wins,
    (SELECT COUNT(*) FROM results WHERE outcome = 'D') AS career_draws,
    (SELECT COUNT(*) FROM results WHERE outcome = 'L') AS career_losses,
    COALESCE((SELECT MAX(streak_len) FROM streaks), 0) AS longest_unbeaten_streak;

-- Q14_head_to_head_record
WITH h2h AS (
    SELECT
        kickoff_utc, match_id,
        CASE
            WHEN home_team_id = 40 AND away_team_id = 7 THEN
                CASE WHEN home_goals_ft > away_goals_ft THEN 'A_WIN'
                     WHEN home_goals_ft = away_goals_ft THEN 'DRAW'
                     ELSE 'B_WIN' END
            WHEN home_team_id = 7 AND away_team_id = 40 THEN
                CASE WHEN away_goals_ft > home_goals_ft THEN 'A_WIN'
                     WHEN away_goals_ft = home_goals_ft THEN 'DRAW'
                     ELSE 'B_WIN' END
        END AS result,
        CASE WHEN home_team_id = 40 THEN home_goals_ft ELSE away_goals_ft END AS a_goals,
        CASE WHEN home_team_id = 7 THEN home_goals_ft ELSE away_goals_ft END AS b_goals
    FROM fact_match
    WHERE is_finished = TRUE
      AND ((home_team_id = 40 AND away_team_id = 7)
        OR (home_team_id = 7 AND away_team_id = 40))
)
SELECT
    COUNT(*) AS matches,
    COUNT(*) FILTER (WHERE result = 'A_WIN') AS team_a_wins,
    COUNT(*) FILTER (WHERE result = 'DRAW') AS draws,
    COUNT(*) FILTER (WHERE result = 'B_WIN') AS team_b_wins,
    SUM(a_goals) AS team_a_goals,
    SUM(b_goals) AS team_b_goals,
    MAX(kickoff_utc) AS last_meeting_utc
FROM h2h;

-- Q15_covid_home_advantage_comparison
WITH grouped AS (
    SELECT
        CASE
            WHEN season_start_year < 2020 THEN 'Before COVID'
            WHEN season_start_year = 2020 THEN '2020/21 · COVID'
            ELSE 'After COVID'
        END AS period,
        CASE
            WHEN season_start_year < 2020 THEN 1
            WHEN season_start_year = 2020 THEN 2
            ELSE 3
        END AS period_rank,
        league_shortcut,
        COUNT(*) AS matches,
        ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) / COUNT(*), 2) AS draw_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) / COUNT(*), 2) AS away_win_pct,
        COUNT(*) FILTER (WHERE attendance IS NULL OR attendance = 0) AS empty_or_null_attendance,
        ROUND(AVG(attendance) FILTER (WHERE attendance > 0), 0) AS avg_attendance
    FROM fact_match
    WHERE is_finished = TRUE
    GROUP BY 1, 2, league_shortcut
)
SELECT
    period, league_shortcut, matches, home_win_pct, draw_pct, away_win_pct,
    empty_or_null_attendance, avg_attendance
FROM grouped
ORDER BY league_shortcut, period_rank;

-- Q16_elo_model_evaluation_metrics_vs_baseline
WITH scored AS (
    SELECT
        actual_outcome,
        elo_p_home, elo_p_draw, elo_p_away,
        baseline_p_home, baseline_p_draw, baseline_p_away,
        CASE actual_outcome
            WHEN 'home' THEN elo_p_home
            WHEN 'draw' THEN elo_p_draw
            ELSE elo_p_away
        END AS elo_p_actual,
        CASE actual_outcome
            WHEN 'home' THEN baseline_p_home
            WHEN 'draw' THEN baseline_p_draw
            ELSE baseline_p_away
        END AS baseline_p_actual
    FROM model_prediction_eval
    WHERE league_shortcut = 'bl1'
      AND season_start_year >= 2019
),
per_model AS (
    SELECT
        'elo' AS model,
        COUNT(*) AS matches,
        AVG(-LN(GREATEST(elo_p_actual, 1e-12))) AS log_loss,
        AVG(
            (elo_p_home - (actual_outcome = 'home')::INT) ^ 2
            + (elo_p_draw - (actual_outcome = 'draw')::INT) ^ 2
            + (elo_p_away - (actual_outcome = 'away')::INT) ^ 2
        ) AS brier_score,
        AVG(CASE WHEN (CASE WHEN elo_p_home > elo_p_draw AND elo_p_home > elo_p_away THEN 'home'
                            WHEN elo_p_draw > elo_p_away THEN 'draw' ELSE 'away' END) = actual_outcome
                 THEN 1.0 ELSE 0.0 END) AS accuracy
    FROM scored

    UNION ALL

    SELECT
        'baseline' AS model,
        COUNT(*) AS matches,
        AVG(-LN(GREATEST(baseline_p_actual, 1e-12))) AS log_loss,
        AVG(
            (baseline_p_home - (actual_outcome = 'home')::INT) ^ 2
            + (baseline_p_draw - (actual_outcome = 'draw')::INT) ^ 2
            + (baseline_p_away - (actual_outcome = 'away')::INT) ^ 2
        ) AS brier_score,
        AVG(CASE WHEN (CASE WHEN baseline_p_home > baseline_p_draw AND baseline_p_home > baseline_p_away THEN 'home'
                            WHEN baseline_p_draw > baseline_p_away THEN 'draw' ELSE 'away' END) = actual_outcome
                 THEN 1.0 ELSE 0.0 END) AS accuracy
    FROM scored
)
SELECT
    model,
    matches,
    ROUND(log_loss::NUMERIC, 6) AS log_loss,
    ROUND(brier_score::NUMERIC, 6) AS brier_score,
    ROUND(accuracy::NUMERIC, 6) AS accuracy
FROM per_model
ORDER BY brier_score;

-- Q17_elo_calibration_curve
SELECT
    model,
    outcome_class,
    bin_lower,
    bin_upper,
    observation_count,
    mean_predicted_probability,
    observed_frequency
FROM model_calibration
WHERE model = 'elo'
ORDER BY outcome_class, bin_lower;

-- Q18_data_health_summary
SELECT
    (SELECT COUNT(*) FROM etl_run_log) AS total_runs,
    (SELECT COUNT(*) FROM etl_run_log WHERE status = 'SUCCESS') AS successful_runs,
    (SELECT COUNT(*) FROM etl_run_log WHERE status = 'FAILED') AS failed_runs,
    (SELECT COUNT(*) FROM dq_results) AS dq_check_results,
    (SELECT COUNT(*) FROM dq_results WHERE passed = FALSE AND severity = 'ERROR') AS failed_error_rules,
    (SELECT COUNT(*) FROM rejected_goal) AS rejected_goal_records,
    (SELECT COUNT(*) FROM table_validation WHERE points_diff <> 0) AS standings_mismatches,
    (SELECT MAX(finished_at) FROM etl_run_log) AS last_completed_run_utc;
