import pandas as pd

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "processed"


def read(name):
    path = DATA_DIR / f"{name}.csv"

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    return pd.read_csv(path)


leagues = read("leagues")
teams = read("teams")
venues = read("venues")
matches = read("matches")
goals = read("goals")
standings = read("standings")


checks = {
    "Exactly two leagues": len(leagues) == 2,
    "Exactly 9,792 matches": len(matches) == 9792,
    "Exactly 576 standings": len(standings) == 576,
    "Unique match IDs": matches["match_id"].is_unique,
    "Unique goal IDs": goals["goal_id"].is_unique,
    "Unique team IDs": teams["team_id"].is_unique,
    "Unique venue IDs": venues["venue_id"].is_unique,
    "Unique standings keys": not standings.duplicated(
        ["league_shortcut", "season_start_year", "team_id"]
    ).any(),
    "No missing match IDs": matches["match_id"].notna().all(),
    "No missing kickoff timestamps": matches["kickoff_utc"].notna().all(),
    "No missing matchdays": matches["matchday"].notna().all(),
    "No finished matches without full-time scores": not (
        matches["is_finished"].astype(bool)
        & (
            matches["home_goals_ft"].isna()
            | matches["away_goals_ft"].isna()
        )
    ).any()
}


print("\n========== TRANSFORM VALIDATION ==========\n")

failed = []

for name, passed in checks.items():

    print(f"{'PASS' if passed else 'FAIL'}: {name}")

    if not passed:
        failed.append(name)


print("\nRecord counts:")
print("Leagues:", len(leagues))
print("Teams:", len(teams))
print("Venues:", len(venues))
print("Matches:", len(matches))
print("Goals:", len(goals))
print("Standings:", len(standings))


if failed:
    raise SystemExit(
        "\nValidation failed: " + ", ".join(failed)
    )

print("\nALL TRANSFORMATION CHECKS PASSED.")
