from sqlalchemy import text
from src.db import engine

EXPECTED_ROWS = 1728
EXPECTED_SIMS = 10000
EXPECTED_SNAPSHOTS = {10, 20, 30}
EXPECTED_LEAGUES = {"bl1", "bl2"}
EXPECTED_SEASONS = set(range(2010, 2026))

checks = []

def check(condition, message):
    if not condition:
        raise AssertionError("FAIL: " + message)
    print("PASS:", message)


with engine.connect() as conn:

    rows = conn.execute(text("""
        SELECT
            league_shortcut,
            season_start_year,
            as_of_matchday,
            team_id,
            expected_points,
            p_title,
            p_top4,
            p_relegation,
            n_sims,
            run_at
        FROM sim_results
        ORDER BY league_shortcut, season_start_year,
                 as_of_matchday, team_id
    """)).mappings().all()

    print("\n========== SIMULATION DATABASE VERIFICATION ==========")

    check(len(rows) == EXPECTED_ROWS,
          f"Exactly {EXPECTED_ROWS:,} simulation records")

    groups = {}

    for row in rows:
        key = (
            row["league_shortcut"],
            row["season_start_year"],
            row["as_of_matchday"]
        )
        groups.setdefault(key, []).append(row)

    check(len(groups) == 96,
          "Exactly 96 league-season-snapshot groups")

    check(
        {r["league_shortcut"] for r in rows} == EXPECTED_LEAGUES,
        "Both Bundesliga leagues present"
    )

    check(
        {r["season_start_year"] for r in rows} == EXPECTED_SEASONS,
        "All 16 seasons from 2010 to 2025 present"
    )

    check(
        {r["as_of_matchday"] for r in rows} == EXPECTED_SNAPSHOTS,
        "All three snapshots present"
    )

    check(
        all(len(group) == 18 for group in groups.values()),
        "Exactly 18 teams in every snapshot"
    )

    check(
        all(r["n_sims"] == EXPECTED_SIMS for r in rows),
        "Every snapshot uses 10,000 simulations"
    )

    check(
        all(r["run_at"] is not None for r in rows),
        "All records have simulation timestamps"
    )

    check(
        all(float(r["expected_points"]) >= 0 for r in rows),
        "Expected points are non-negative"
    )

    probability_columns = [
        "p_title", "p_top4", "p_relegation"
    ]

    check(
        all(
            0 <= float(r[column]) <= 1
            for r in rows
            for column in probability_columns
        ),
        "All probabilities are between 0 and 1"
    )

    duplicate_check = conn.execute(text("""
        SELECT COUNT(*)
        FROM (
            SELECT
                league_shortcut,
                season_start_year,
                as_of_matchday,
                team_id
            FROM sim_results
            GROUP BY
                league_shortcut,
                season_start_year,
                as_of_matchday,
                team_id
            HAVING COUNT(*) > 1
        ) duplicates
    """)).scalar_one()

    check(duplicate_check == 0,
          "No duplicate team-snapshot records")

    print("\n========== PROBABILITY CONSISTENCY ==========")

    for key, group in groups.items():

        title_sum = sum(float(r["p_title"]) for r in group)
        top4_sum = sum(float(r["p_top4"]) for r in group)
        relegation_sum = sum(
            float(r["p_relegation"]) for r in group
        )

        if abs(title_sum - 1.0) > 0.0011:
            raise AssertionError(
                f"Title probability mismatch: {key}: {title_sum}"
            )

        if abs(top4_sum - 4.0) > 0.0011:
            raise AssertionError(
                f"Top-4 probability mismatch: {key}: {top4_sum}"
            )

        if abs(relegation_sum - 3.0) > 0.0011:
            raise AssertionError(
                f"Relegation probability mismatch: {key}: "
                f"{relegation_sum}"
            )

    print("PASS: Title probabilities sum to approximately 1 per snapshot")
    print("PASS: Top-4 probabilities sum to approximately 4 per snapshot")
    print("PASS: Relegation probabilities sum to approximately 3 per snapshot")

    print("\n========== SAMPLE RESULTS ==========")

    sample = conn.execute(text("""
        SELECT
            s.league_shortcut,
            s.season_start_year,
            s.as_of_matchday,
            t.team_name,
            s.expected_points,
            s.p_title,
            s.p_top4,
            s.p_relegation
        FROM sim_results s
        JOIN dim_team t ON t.team_id = s.team_id
        WHERE s.league_shortcut = 'bl1'
          AND s.season_start_year = 2025
          AND s.as_of_matchday = 10
        ORDER BY s.p_title DESC, s.expected_points DESC
        LIMIT 5
    """)).mappings().all()

    for row in sample:
        print(dict(row))

    check(len(sample) == 5,
          "Sample query returns five teams")

    print("\n========== FINAL RESULT ==========")
    print("ALL SIMULATION DATABASE CHECKS PASSED.")
