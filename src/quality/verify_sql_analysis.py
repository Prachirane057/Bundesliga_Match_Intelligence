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
]

print("\n========== ANALYTICS OUTPUT VERIFICATION ==========")

for name in expected_queries:

    path = OUTPUT_DIR / f"{name}.csv"

    if not path.exists():
        raise FileNotFoundError(f"Missing output: {path}")

    df = pd.read_csv(path)

    if df.empty:
        raise ValueError(f"Empty output: {name}")

    print(f"PASS: {name} | {len(df):,} rows")

summary_path = OUTPUT_DIR / "analytics_execution_summary.csv"

if not summary_path.exists():
    raise FileNotFoundError("Analytics execution summary missing.")

summary = pd.read_csv(summary_path)

if len(summary) != 10:
    raise ValueError("Expected exactly 10 executed queries.")

sql_path = ROOT / "sql" / "analysis_queries.sql"

if not sql_path.exists():
    raise FileNotFoundError("Combined SQL file missing.")

print("\nPASS: All 10 analytical CSV files exist and contain data.")
print("PASS: Execution summary contains 10 queries.")
print("PASS: Combined SQL file exists.")
print("\nALL ANALYTICS OUTPUT CHECKS PASSED.")
