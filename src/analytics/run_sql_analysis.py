from pathlib import Path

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
"""
}


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save all analytical SQL in one documented SQL file.
    sql_parts = [
        "-- BUNDESLIGA MATCH INTELLIGENCE: ANALYTICAL QUERIES",
        "-- Generated by src.analytics.run_sql_analysis"
    ]

    for name, query in QUERIES.items():
        sql_parts.append(f"\n-- {name}\n{query.strip()};")

    SQL_OUTPUT.write_text(
        "\n".join(sql_parts) + "\n",
        encoding="utf-8"
    )

    print("\n========== SQL ANALYTICS EXECUTION ==========")

    summary = []

    with engine.connect() as conn:

        for name, query in QUERIES.items():

            df = pd.read_sql_query(text(query), conn)

            if df.empty:
                raise ValueError(f"{name} returned no records.")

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

    if len(summary_df) != len(QUERIES):
        raise ValueError("Not all analytical queries were executed.")

    print("\n========== FINAL SUMMARY ==========")
    print(f"Queries executed: {len(summary_df)}")
    print(f"SQL file: {SQL_OUTPUT}")
    print(f"CSV folder: {OUTPUT_DIR}")
    print(f"Summary: {summary_path}")
    print("ALL SQL ANALYTICS QUERIES EXECUTED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
