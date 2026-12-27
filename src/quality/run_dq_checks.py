import argparse

from sqlalchemy import text

from src.db import engine
from src.quality.goal_placeholders import empty_goal_placeholder_sql


DQ_CHECKS = [
    {
        "name": "duplicate_match_ids",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT match_id
                FROM fact_match
                GROUP BY match_id
                HAVING COUNT(*) > 1
            ) x
        """
    },
    {
        "name": "duplicate_goal_ids",
        "table": "fact_goal",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT goal_id
                FROM fact_goal
                GROUP BY goal_id
                HAVING COUNT(*) > 1
            ) x
        """
    },
    {
        "name": "finished_matches_missing_ft_scores",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM fact_match
            WHERE is_finished = TRUE
              AND (
                  home_goals_ft IS NULL
                  OR away_goals_ft IS NULL
              )
        """
    },
    {
        "name": "negative_match_scores",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM fact_match
            WHERE home_goals_ft < 0 OR away_goals_ft < 0
        """
    },
    {
        "name": "invalid_match_kickoff_season_window",
        "table": "fact_match",
        "severity": "WARN",
        "sql": """
            SELECT COUNT(*)
            FROM fact_match
            WHERE kickoff_utc IS NOT NULL
              AND (
                  kickoff_utc < (
                      make_date(season_start_year, 7, 1)::timestamp
                      AT TIME ZONE 'UTC'
                  )
                  OR kickoff_utc >= (
                      make_date(season_start_year + 1, 7, 1)::timestamp
                      AT TIME ZONE 'UTC'
                  )
              )
        """
    },
    {
        "name": "same_home_away_team",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM fact_match
            WHERE home_team_id = away_team_id
        """
    },
    {
        "name": "invalid_match_dimension_references",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM fact_match m
            WHERE NOT EXISTS (
                SELECT 1 FROM dim_team t
                WHERE t.team_id = m.home_team_id
            )
            OR NOT EXISTS (
                SELECT 1 FROM dim_team t
                WHERE t.team_id = m.away_team_id
            )
            OR NOT EXISTS (
                SELECT 1 FROM dim_league l
                WHERE l.league_shortcut = m.league_shortcut
            )
        """
    },
    {
        "name": "orphan_goal_match_references",
        "table": "fact_goal",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM fact_goal g
            WHERE NOT EXISTS (
                SELECT 1
                FROM fact_match m
                WHERE m.match_id = g.match_id
            )
        """
    },
    {
        "name": "empty_goal_placeholders",
        "table": "fact_goal",
        "severity": "ERROR",
        "sql": f"""
            SELECT COUNT(*)
            FROM fact_goal
            WHERE {empty_goal_placeholder_sql()}
        """
    },
    {
        "name": "goal_event_scoreboard_mismatches",
        "table": "fact_goal",
        "severity": "WARN",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT m.match_id
                FROM fact_match m
                LEFT JOIN fact_goal g ON g.match_id = m.match_id
                WHERE m.is_finished = TRUE
                  AND m.home_goals_ft IS NOT NULL
                  AND m.away_goals_ft IS NOT NULL
                GROUP BY
                    m.match_id,
                    m.home_goals_ft,
                    m.away_goals_ft
                HAVING COUNT(g.goal_id) <>
                    m.home_goals_ft + m.away_goals_ft
            ) mismatches
        """
    },
    {
        "name": "invalid_goal_minutes",
        "table": "fact_goal",
        "severity": "WARN",
        "sql": """
            SELECT COUNT(*)
            FROM fact_goal
            WHERE minute IS NOT NULL
              AND (minute < 0 OR minute > 130)
        """
    },
    {
        "name": "standings_reconciliation",
        "table": "table_validation",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM table_validation
            WHERE official_points IS NULL
               OR computed_points IS NULL
               OR official_goals_for IS NULL
               OR computed_goals_for IS NULL
               OR official_goals_against IS NULL
               OR computed_goals_against IS NULL
               OR official_won IS NULL
               OR computed_won IS NULL
               OR official_draw IS NULL
               OR computed_draw IS NULL
               OR official_lost IS NULL
               OR computed_lost IS NULL
               OR official_goal_difference IS NULL
               OR official_points IS DISTINCT FROM computed_points
               OR official_goals_for IS DISTINCT FROM computed_goals_for
               OR official_goals_against IS DISTINCT FROM computed_goals_against
               OR official_won IS DISTINCT FROM computed_won
               OR official_draw IS DISTINCT FROM computed_draw
               OR official_lost IS DISTINCT FROM computed_lost
               OR official_goal_difference IS DISTINCT FROM
                    official_goals_for - official_goals_against
        """
    },
    {
        "name": "standings_points_mismatches",
        "table": "table_validation",
        "severity": "WARN",
        "sql": """
            SELECT COUNT(*)
            FROM table_validation
            WHERE points_diff <> 0
        """
    },
    {
        "name": "exactly_two_elo_records_per_match",
        "table": "elo_rating",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT
                    m.match_id,
                    COUNT(e.team_id) AS elo_records
                FROM fact_match m
                LEFT JOIN elo_rating e
                    ON e.match_id = m.match_id
                WHERE m.is_finished = TRUE
                  AND m.home_goals_ft IS NOT NULL
                  AND m.away_goals_ft IS NOT NULL
                GROUP BY m.match_id
                HAVING COUNT(e.team_id) <> 2
            ) x
        """
    },
    {
        "name": "elo_updates_zero_sum",
        "table": "elo_rating",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT
                    match_id,
                    COUNT(*) AS team_records,
                    SUM(rating_after - rating_before) AS net_change
                FROM elo_rating
                GROUP BY match_id
                HAVING COUNT(*) <> 2
                    OR ABS(
                        SUM(rating_after - rating_before)
                    ) > 0.0001
            ) x
        """
    },
    {
        "name": "elo_rating_bounds",
        "table": "elo_rating",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM elo_rating
            WHERE rating_before IS NULL
               OR rating_after IS NULL
               OR rating_before NOT BETWEEN 1000 AND 2200
               OR rating_after NOT BETWEEN 1000 AND 2200
        """
    },
    {
        "name": "simulation_probability_totals",
        "table": "sim_results",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT
                    league_shortcut,
                    season_start_year,
                    as_of_matchday,
                    SUM(p_title) AS title_total,
                    SUM(p_top4) AS top4_total,
                    SUM(p_relegation) AS relegation_total
                FROM sim_results
                GROUP BY
                    league_shortcut,
                    season_start_year,
                    as_of_matchday
                HAVING ABS(SUM(p_title) - 1.0) > 0.0001
                    OR ABS(SUM(p_top4) - 4.0) > 0.0001
                    OR ABS(SUM(p_relegation) - 3.0) > 0.0001
            ) x
        """
    },
    {
        "name": "simulation_coverage_and_count",
        "table": "sim_results",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT
                    league_shortcut,
                    season_start_year,
                    as_of_matchday,
                    COUNT(*) AS team_count,
                    MIN(n_sims) AS min_sims,
                    MAX(n_sims) AS max_sims
                FROM sim_results
                GROUP BY
                    league_shortcut,
                    season_start_year,
                    as_of_matchday
                HAVING COUNT(*) <> 18
                    OR MIN(n_sims) <> 10000
                    OR MAX(n_sims) <> 10000
            ) x
        """
    },
    {
        "name": "simulation_probability_bounds",
        "table": "sim_results",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM sim_results
            WHERE p_title NOT BETWEEN 0 AND 1
               OR p_top4 NOT BETWEEN 0 AND 1
               OR p_relegation NOT BETWEEN 0 AND 1
               OR n_sims <> 10000
        """
    },
    {
        "name": "complete_season_match_count",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT league_shortcut, season_start_year
                FROM fact_match
                WHERE season_start_year < EXTRACT(YEAR FROM CURRENT_DATE)
                GROUP BY league_shortcut, season_start_year
                HAVING COUNT(*) <> 306
                    OR COUNT(*) FILTER (
                        WHERE is_finished = TRUE
                          AND home_goals_ft IS NOT NULL
                          AND away_goals_ft IS NOT NULL
                    ) <> 306
            ) incomplete_seasons
        """
    },
    {
        "name": "complete_season_team_match_count",
        "table": "fact_match",
        "severity": "ERROR",
        "sql": """
            SELECT COUNT(*)
            FROM (
                SELECT
                    league_shortcut,
                    season_start_year,
                    team_id,
                    COUNT(*) AS played
                FROM (
                    SELECT
                        league_shortcut,
                        season_start_year,
                        home_team_id AS team_id
                    FROM fact_match
                    WHERE season_start_year < EXTRACT(YEAR FROM CURRENT_DATE)
                      AND is_finished = TRUE
                      AND home_goals_ft IS NOT NULL
                      AND away_goals_ft IS NOT NULL
                    UNION ALL
                    SELECT
                        league_shortcut,
                        season_start_year,
                        away_team_id AS team_id
                    FROM fact_match
                    WHERE season_start_year < EXTRACT(YEAR FROM CURRENT_DATE)
                      AND is_finished = TRUE
                      AND home_goals_ft IS NOT NULL
                      AND away_goals_ft IS NOT NULL
                ) team_matches
                GROUP BY league_shortcut, season_start_year, team_id
                HAVING COUNT(*) <> 34
            ) invalid_team_seasons
        """
    }
]


def create_run():
    with engine.begin() as connection:
        return connection.execute(text("""
            INSERT INTO etl_run_log (
                pipeline_step,
                status
            )
            VALUES (
                'data_quality_checks',
                'RUNNING'
            )
            RETURNING run_id
        """)).scalar_one()


def finish_run(run_id, status, rows_loaded, error_message=None):
    with engine.begin() as connection:
        connection.execute(text("""
            UPDATE etl_run_log
            SET
                finished_at = now(),
                status = :status,
                rows_loaded = :rows_loaded,
                error_message = :error_message
            WHERE run_id = :run_id
        """), {
            "run_id": run_id,
            "status": status,
            "rows_loaded": rows_loaded,
            "error_message": error_message
        })


def main(phase="full"):
    print("\n========== DATA QUALITY CHECKS ==========\n")

    if phase not in ("core", "full"):
        raise ValueError("Phase must be core or full.")

    checks = DQ_CHECKS
    if phase == "core":
        checks = [
            check for check in DQ_CHECKS
            if check["table"] not in {"elo_rating", "sim_results"}
        ]

    run_id = create_run()
    print(f"DQ Run ID: {run_id}\n")

    results = []

    try:
        with engine.begin() as connection:
            for check in checks:
                failed_rows = connection.execute(
                    text(check["sql"])
                ).scalar_one()

                passed = failed_rows == 0

                results.append({
                    "run_id": run_id,
                    "rule_name": check["name"],
                    "table_name": check["table"],
                    "severity": check["severity"],
                    "passed": passed,
                    "failed_rows": failed_rows
                })

                status_text = "PASS" if passed else "FAIL"

                print(
                    f"{status_text}: {check['name']} "
                    f"| Failed rows: {failed_rows}"
                )

            connection.execute(
                text("""
                    INSERT INTO dq_results (
                        run_id,
                        rule_name,
                        table_name,
                        severity,
                        passed,
                        failed_rows
                    )
                    VALUES (
                        :run_id,
                        :rule_name,
                        :table_name,
                        :severity,
                        :passed,
                        :failed_rows
                    )
                """),
                results
            )

        error_failures = [
            result for result in results
            if not result["passed"]
            and result["severity"] == "ERROR"
        ]

        warning_failures = [
            result for result in results
            if not result["passed"]
            and result["severity"] == "WARN"
        ]

        final_status = "FAILED" if error_failures else "SUCCESS"

        error_message = None
        if error_failures:
            error_message = (
                "Failed ERROR checks: "
                + ", ".join(r["rule_name"] for r in error_failures)
            )

        finish_run(
            run_id,
            final_status,
            len(results),
            error_message
        )

        print("\n========== DQ SUMMARY ==========")
        print(f"Run ID: {run_id}")
        print(f"Total checks: {len(results)}")
        print(f"Passed: {sum(r['passed'] for r in results)}")
        print(f"Failed: {sum(not r['passed'] for r in results)}")
        print(f"ERROR failures: {len(error_failures)}")
        print(f"WARN failures: {len(warning_failures)}")
        print(f"Final status: {final_status}")

        if final_status == "FAILED":
            raise SystemExit(1)

    except SystemExit:
        raise

    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"[:4000]

        try:
            finish_run(
                run_id,
                "FAILED",
                len(results),
                message
            )
        except Exception as log_error:
            print(f"Could not update DQ run log: {log_error}")

        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run database quality checks.")
    parser.add_argument("--phase", choices=("core", "full"), default="full")
    main(parser.parse_args().phase)
