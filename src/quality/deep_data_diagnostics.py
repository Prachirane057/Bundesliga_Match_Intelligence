import json
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from src.db import engine

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("value"), list):
        return data["value"]
    return data

print("\n" + "=" * 70)
print("DEEP DATA DIAGNOSTICS")
print("=" * 70)

# 1. Correct raw standings key check using filenames
print("\n[1] RAW STANDINGS: CORRECT DUPLICATE CHECK")

all_keys = []
zero_groups = []

for path in sorted((RAW / "standings").glob("*.json")):
    match = re.match(r"^(bl[12])_(\d{4})", path.stem)
    if not match:
        print("UNRECOGNIZED FILE:", path.name)
        continue

    league, year = match.groups()
    records = read_json(path)

    ids = []
    for row in records:
        team_id = row.get("teamInfoId") or row.get("teamId")
        ids.append(team_id)
        all_keys.append((league, int(year), team_id))

    if all(x is not None for x in ids):
        if len(ids) != len(set(ids)):
            print("DUPLICATE TEAM IDs:", path.name)

    all_zero = all(
        (row.get(k) or 0) == 0
        for row in records
        for k in ("points", "matches", "goals", "opponentGoals")
    )

    if all_zero:
        zero_groups.append((league, int(year), len(records)))

print("Total standings keys:", len(all_keys))
print("Unique standings keys:", len(set(all_keys)))
print("Duplicate keys:", len(all_keys) - len(set(all_keys)))
print("All-zero raw groups:", zero_groups)

# 2. Processed standings vs database
print("\n[2] PROCESSED STANDINGS VS DATABASE")

csv_path = PROCESSED / "standings.csv"
csv = pd.read_csv(csv_path)

with engine.connect() as conn:
    db = pd.read_sql(
        text("""
            SELECT league_shortcut, season_start_year, team_id,
                   official_points, official_goals_for,
                   official_goals_against, official_goal_difference,
                   official_matches, official_won, official_draw,
                   official_lost
            FROM table_validation
        """),
        conn
    )

compare_cols = [
    "official_points",
    "official_goals_for",
    "official_goals_against",
    "official_goal_difference",
    "official_matches",
    "official_won",
    "official_draw",
    "official_lost",
]

keys = ["league_shortcut", "season_start_year", "team_id"]

merged = csv.merge(
    db,
    on=keys,
    how="outer",
    suffixes=("_csv", "_db"),
    indicator=True
)

print("CSV rows:", len(csv))
print("DB rows:", len(db))
print("Unmatched rows:", int((merged["_merge"] != "both").sum()))

for col in compare_cols:
    left = pd.to_numeric(merged[f"{col}_csv"], errors="coerce")
    right = pd.to_numeric(merged[f"{col}_db"], errors="coerce")
    mismatch = left.ne(right) & ~(left.isna() & right.isna())
    print(f"{col} mismatches: {int(mismatch.sum())}")

print("\nCSV all-zero groups:")
csv_zero = csv[
    (csv["official_points"] == 0)
    & (csv["official_matches"] == 0)
]
print(
    csv_zero.groupby(["league_shortcut", "season_start_year"])
    .size().to_string()
    if not csv_zero.empty else "None"
)

print("\nDatabase all-zero groups:")
db_zero = db[
    (db["official_points"] == 0)
    & (db["official_matches"] == 0)
]
print(
    db_zero.groupby(["league_shortcut", "season_start_year"])
    .size().to_string()
    if not db_zero.empty else "None"
)

# 3. Missing team short name
print("\n[3] MISSING TEAM SHORT NAME")

teams = pd.read_csv(PROCESSED / "teams.csv")
missing_teams = teams[teams["short_name"].isna()]

if missing_teams.empty:
    print("None")
else:
    print(missing_teams.to_string(index=False))
    missing_ids = set(missing_teams["team_id"].dropna().astype(int))

    for path in sorted((RAW / "matches").glob("*.json")):
        for match in read_json(path):
            for side in ("team1", "team2"):
                team = match.get(side) or {}
                if team.get("teamId") in missing_ids:
                    print("RAW TEAM OBJECT:", path.name, team)

# 4. Missing venue details
print("\n[4] MISSING VENUE DETAILS")

venues = pd.read_csv(PROCESSED / "venues.csv")
missing_venues = venues[
    venues["city"].isna() | venues["stadium"].isna()
]
print("Missing venue rows:", len(missing_venues))
print(missing_venues.to_string(index=False))

missing_venue_ids = set(
    missing_venues["venue_id"].dropna().astype(int)
)

for path in sorted((RAW / "matches").glob("*.json")):
    for match in read_json(path):
        loc = match.get("location") or {}
        if loc.get("locationID") in missing_venue_ids:
            print(
                "RAW LOCATION:",
                path.name,
                match.get("matchID"),
                loc
            )

# 5. Missing goal fields and suspicious minutes
print("\n[5] GOAL FIELD DIAGNOSTICS")

goals = pd.read_csv(PROCESSED / "goals.csv")
print("Goal rows:", len(goals))
print("Missing fields:")
print(goals.isna().sum().to_string())

for field in ("minute", "scorer_name", "scoring_team_id"):
    print(f"\nExamples with missing {field}:")
    cols = [
        c for c in [
            "goal_id", "match_id", "minute", "scorer_id",
            "scorer_name", "scoring_team_id",
            "is_penalty", "is_own_goal", "is_overtime"
        ] if c in goals.columns
    ]
    print(
        goals.loc[goals[field].isna(), cols]
        .head(15).to_string(index=False)
    )

print("\nGoal minutes above 120:")
if "minute" in goals:
    print(
        goals.loc[goals["minute"] > 120]
        [[c for c in ["goal_id", "match_id", "minute",
                      "scorer_name", "is_overtime"] if c in goals.columns]]
        .head(30).to_string(index=False)
    )

# 6. Compare selected processed goals with raw API records
print("\n[6] RAW GOAL EXAMPLES FOR MISSING FIELDS")

missing_goal_ids = set(
    goals.loc[
        goals["minute"].isna() | goals["scorer_name"].isna(),
        "goal_id"
    ].dropna().astype(int).head(15)
)

high_minute_ids = set(
    goals.loc[goals["minute"] > 120, "goal_id"]
    .dropna().astype(int).head(15)
)

wanted = missing_goal_ids | high_minute_ids

found = 0
for path in sorted((RAW / "matches").glob("*.json")):
    for match in read_json(path):
        for goal in match.get("goals") or []:
            if goal.get("goalID") in wanted:
                print(
                    path.name,
                    "MATCH:", match.get("matchID"),
                    "RAW GOAL:", goal
                )
                found += 1

print("Raw goal examples found:", found)

print("\n" + "=" * 70)
print("DEEP DIAGNOSTICS COMPLETE")
print("=" * 70)
