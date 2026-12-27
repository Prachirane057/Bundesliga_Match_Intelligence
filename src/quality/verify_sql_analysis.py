from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data" / "processed" / "analytics"

expected_queries = [
    "Q01_league_season_overview",
    "Q02_team_season_performance",
    "Q03_home_advantage_by_season",
    "Q04_goals_trend_by_season",
    "Q05_top_scorers",
    "Q06_end_of_season_elo",
    "Q07_average_elo_movement",
    "Q08_monte_carlo_title_contenders",
    "Q09_simulation_probability_summary",
    "Q10_standings_reconciliation",
    "Q11_time_machine_standings",
    "Q12_points_progression_by_matchday",
    "Q13_team_career_record_and_longest_unbeaten_streak",
    "Q14_head_to_head_record",
    "Q15_covid_home_advantage_comparison",
    "Q16_elo_model_evaluation_metrics_vs_baseline",
    "Q17_elo_calibration_curve",
    "Q18_data_health_summary",
    "Q19_goals_by_15_minute_bucket",
    "Q20_halftime_lead_and_win_probability",
    "Q21_biggest_two_goal_comebacks",
    "Q22_late_goals_changing_final_result",
    "Q23_attendance_by_stadium_and_home_points_correlation",
    "Q24_highest_goal_matchday",
    "Q25_official_standings_mismatch_details",
    "Q26_goal_event_scoreboard_reconciliation",
    "Q27_team_rolling_last_five_match_points",
    "Q28_promoted_club_first_bl1_season_and_pre_promotion_elo",
    "Q29_top_ten_elo_ratings_with_match_date",
    "Q30_test_season_elo_favourite_win_share",
]

print("\n========== ANALYTICS OUTPUT VERIFICATION ==========")

for name in expected_queries:

    path = OUTPUT_DIR / f"{name}.csv"

    if not path.exists():
        raise FileNotFoundError(f"Missing output: {path}")

    df = pd.read_csv(path)

    if df.empty and name != "Q25_official_standings_mismatch_details":
        raise ValueError(f"Empty output: {name}")

    if name == "Q25_official_standings_mismatch_details" and df.empty:
        print(f"PASS: {name} | 0 rows (no standings mismatches)")
    else:
        print(f"PASS: {name} | {len(df):,} rows")

summary_path = OUTPUT_DIR / "analytics_execution_summary.csv"

if not summary_path.exists():
    raise FileNotFoundError("Analytics execution summary missing.")

summary = pd.read_csv(summary_path)

if len(summary) != len(expected_queries):
    raise ValueError(
        f"Expected {len(expected_queries)} executed queries; "
        f"found {len(summary)}."
    )

sql_path = ROOT / "sql" / "analysis_queries.sql"

if not sql_path.exists():
    raise FileNotFoundError("Combined SQL file missing.")

print(f"\nPASS: All {len(expected_queries)} analytical CSV files contain data.")
print(f"PASS: Execution summary contains {len(expected_queries)} queries.")
print("PASS: Combined SQL file exists.")
print("\nALL ANALYTICS OUTPUT CHECKS PASSED.")
