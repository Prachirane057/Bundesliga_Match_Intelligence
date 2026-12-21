import json
from pathlib import Path
from collections import Counter

import pandas as pd
from sqlalchemy import text

from src.db import engine

ROOT = Path(__file__).resolve().parents[2]
RAW_MATCHES = ROOT / "data" / "raw" / "matches"
RAW_STANDINGS = ROOT / "data" / "raw" / "standings"
PROCESSED = ROOT / "data" / "processed"

passed = 0
failed = 0
warnings = 0

def check(label, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS: {label}" + (f" | {detail}" if detail else ""))
    else:
        failed += 1
        print(f"FAIL: {label}" + (f" | {detail}" if detail else ""))

def warn(label, detail=""):
    global warnings
    warnings += 1
    print(f"REVIEW: {label}" + (f" | {detail}" if detail else ""))

def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get("value"), list):
        data = data["value"]
    return data

def get_final_result(match):
    results = match.get("matchResults") or []
    candidates = [
        r for r in results
        if r.get("resultTypeKind") == "After90Minutes"
        or str(r.get("resultName", "")).strip().lower() == "endergebnis"
    ]
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda r: r.get("resultOrderID") or 0
    )

print("\n" + "=" * 65)
print("BUNDESLIGA PROJECT - FULL DATA QUALITY AUDIT")
print("=" * 65)

# --------------------------------------------------
# 1. RAW DATA INVENTORY
# --------------------------------------------------

print("\n[1] RAW DATA INVENTORY")

match_files = sorted(RAW_MATCHES.glob("*.json"))
standing_files = sorted(RAW_STANDINGS.glob("*.json"))

check("32 raw match files", len(match_files) == 32, str(len(match_files)))
check("32 raw standings files", len(standing_files) == 32, str(len(standing_files)))

raw_matches = []
raw_standings = []
raw_file_errors = []

for path in match_files:
    try:
        data = load_json(path)
        if not isinstance(data, list):
            raise ValueError("Expected a JSON list")
        raw_matches.extend(data)
    except Exception as exc:
        raw_file_errors.append(f"{path.name}: {exc}")

raw_standings_with_source = []

for path in standing_files:
    try:
        data = load_json(path)
        if not isinstance(data, list):
            raise ValueError("Expected a JSON list")

        parts = path.stem.split("_")
        if len(parts) < 2:
            raise ValueError(f"Cannot identify league and season from filename: {path.name}")

        league_shortcut = parts[0]
        season_start_year = int(parts[1])

        raw_standings.extend(data)

        for standing in data:
            raw_standings_with_source.append(
                (league_shortcut, season_start_year, standing)
            )

    except Exception as exc:
        raw_file_errors.append(f"{path.name}: {exc}")

check("All raw JSON files readable", len(raw_file_errors) == 0,
      f"{len(raw_file_errors)} errors")

for error in raw_file_errors:
    print("  ERROR:", error)

check("Raw match count", len(raw_matches) == 9792, str(len(raw_matches)))
check("Raw standings count", len(raw_standings) == 576, str(len(raw_standings)))

# --------------------------------------------------
# 2. RAW MATCH QUALITY
# --------------------------------------------------

print("\n[2] RAW MATCH QUALITY")

raw_match_ids = [m.get("matchID") for m in raw_matches]
check(
    "No duplicate raw match IDs",
    len(raw_match_ids) == len(set(raw_match_ids)),
    f"{len(raw_match_ids)} IDs"
)

missing_match_ids = sum(m.get("matchID") is None for m in raw_matches)
missing_dates = sum(not m.get("matchDateTime") for m in raw_matches)
missing_teams = sum(
    not m.get("team1") or not m.get("team2")
    for m in raw_matches
)
same_team_fixtures = sum(
    (m.get("team1") or {}).get("teamId")
    == (m.get("team2") or {}).get("teamId")
    for m in raw_matches
)

check("No missing match IDs", missing_match_ids == 0, str(missing_match_ids))
check("No missing match dates", missing_dates == 0, str(missing_dates))
check("No missing team objects", missing_teams == 0, str(missing_teams))
check("No same-team fixtures", same_team_fixtures == 0, str(same_team_fixtures))

finished = [m for m in raw_matches if m.get("matchIsFinished")]
missing_ft = [
    m.get("matchID") for m in finished
    if get_final_result(m) is None
]

check(
    "Finished matches have final results",
    len(missing_ft) == 0,
    f"{len(missing_ft)} missing"
)

invalid_scores = []
for m in finished:
    result = get_final_result(m)
    if result is None:
        continue
    h, a = result.get("pointsTeam1"), result.get("pointsTeam2")
    if h is None or a is None or h < 0 or a < 0:
        invalid_scores.append(m.get("matchID"))

check(
    "Finished match scores are valid",
    len(invalid_scores) == 0,
    f"{len(invalid_scores)} invalid"
)

raw_goal_count = sum(len(m.get("goals") or []) for m in raw_matches)
print(f"Raw goal objects: {raw_goal_count}")

# --------------------------------------------------
# 3. RAW STANDINGS QUALITY
# --------------------------------------------------

print("\n[3] RAW STANDINGS QUALITY")

standing_keys = [
    (
        league_shortcut,
        season_start_year,
        s.get("teamInfoId") or s.get("teamId")
    )
    for league_shortcut, season_start_year, s in raw_standings_with_source
]

check(
    "No duplicate raw standings keys",
    len(standing_keys) == len(set(standing_keys)),
    f"{len(standing_keys)} keys"
)

missing_standing_values = sum(
    s.get("teamInfoId") is None
    and s.get("teamId") is None
    for _, _, s in raw_standings_with_source
)

check(
    "Standings have team identifiers",
    missing_standing_values == 0,
    str(missing_standing_values)
)

zero_standing_groups = Counter()
for league_shortcut, season_start_year, s in raw_standings_with_source:
    if all(
        (s.get(k) or 0) == 0
        for k in ("points", "matches", "goals", "opponentGoals")
    ):
        zero_standing_groups[
            (league_shortcut, season_start_year)
        ] += 1

print("All-zero standings groups:", dict(zero_standing_groups))
if zero_standing_groups:
    warn(
        "All-zero raw standings detected",
        "Expected BL2 2010 reconstruction; verify provenance in database"
    )

# --------------------------------------------------
# 4. PROCESSED CSV INSPECTION
# --------------------------------------------------

print("\n[4] PROCESSED CSV INSPECTION")

files = {
    "leagues": "leagues.csv",
    "teams": "teams.csv",
    "venues": "venues.csv",
    "matches": "matches.csv",
    "goals": "goals.csv",
    "standings": "standings.csv",
    "rejected_goals": "rejected_goals.csv",
}

dfs = {}
for name, filename in files.items():
    path = PROCESSED / filename
    if not path.exists():
        check(f"{filename} exists", False)
        continue

    try:
        df = pd.read_csv(path)
        dfs[name] = df
        print(f"\n{name}: {df.shape[0]} rows x {df.shape[1]} columns")
        print("  Columns:", ", ".join(df.columns.astype(str)))
        print("  Missing values:", int(df.isna().sum().sum()))

        missing_profile = df.isna().sum()
        missing_profile = missing_profile[missing_profile > 0]
        if not missing_profile.empty:
            print("  Missing-value details:")
            print(missing_profile.to_string())

    except Exception as exc:
        check(f"{filename} readable", False, str(exc))

expected_rows = {
    "leagues": 2,
    "teams": 55,
    "venues": 274,
    "matches": 9792,
    "goals": 27982,
    "standings": 576,
    "rejected_goals": 1,
}

for name, expected in expected_rows.items():
    if name in dfs:
        check(
            f"{name} processed row count",
            len(dfs[name]) == expected,
            f"actual={len(dfs[name])}, expected={expected}"
        )

# --------------------------------------------------
# 5. PROCESSED KEYS AND RELATIONSHIPS
# --------------------------------------------------

print("\n[5] PROCESSED KEYS AND RELATIONSHIPS")

key_columns = {
    "leagues": "league_shortcut",
    "teams": "team_id",
    "venues": "venue_id",
    "matches": "match_id",
    "goals": "goal_id",
}

for name, column in key_columns.items():
    if name not in dfs or column not in dfs[name].columns:
        check(f"{name} key column available", False, column)
        continue

    df = dfs[name]
    check(
        f"{name} key uniqueness",
        df[column].notna().all() and not df[column].duplicated().any(),
        column
    )

if "matches" in dfs and "goals" in dfs:
    m = dfs["matches"]
    g = dfs["goals"]

    if "match_id" in m and "match_id" in g:
        missing_goal_matches = (~g["match_id"].isin(m["match_id"])).sum()
        check(
            "All goals reference existing matches",
            missing_goal_matches == 0,
            str(missing_goal_matches)
        )

    if {"home_team_id", "away_team_id"}.issubset(m.columns):
        bad_fixtures = (
            m["home_team_id"].isna()
            | m["away_team_id"].isna()
            | (m["home_team_id"] == m["away_team_id"])
        ).sum()
        check("Processed fixtures have valid teams", bad_fixtures == 0,
              str(bad_fixtures))

    if {"home_goals_ft", "away_goals_ft"}.issubset(m.columns):
        bad_scores = (
            (m["home_goals_ft"].dropna() < 0).sum()
            + (m["away_goals_ft"].dropna() < 0).sum()
        )
        check("No negative full-time scores", bad_scores == 0, str(bad_scores))

    if {"score_home_after", "score_away_after"}.issubset(g.columns):
        bad_goal_scores = (
            g["score_home_after"].isna()
            | g["score_away_after"].isna()
            | (g["score_home_after"] < 0)
            | (g["score_away_after"] < 0)
        ).sum()
        check("Processed goal scores are valid", bad_goal_scores == 0,
              str(bad_goal_scores))

# --------------------------------------------------
# 6. REJECTED RECORD ACCOUNTING
# --------------------------------------------------

print("\n[6] REJECTED RECORD ACCOUNTING")

processed_goal_count = len(dfs["goals"]) if "goals" in dfs else 0
rejected_count = len(dfs["rejected_goals"]) if "rejected_goals" in dfs else 0

check(
    "Raw goals accounted for by valid + rejected records",
    processed_goal_count + rejected_count == raw_goal_count,
    f"{processed_goal_count} valid + {rejected_count} rejected = {raw_goal_count} raw"
)

if "rejected_goals" in dfs:
    print("Rejected records:")
    print(dfs["rejected_goals"].to_string(index=False))

# --------------------------------------------------
# 7. DATABASE AUDIT
# --------------------------------------------------

print("\n[7] POSTGRESQL DATABASE AUDIT")

db_tables = [
    "dim_league",
    "dim_team",
    "dim_venue",
    "fact_match",
    "fact_goal",
    "rejected_goal",
    "table_validation",
    "elo_rating",
    "sim_results",
]

with engine.connect() as conn:
    for table in db_tables:
        try:
            count = conn.execute(
                text(f'SELECT COUNT(*) FROM "{table}"')
            ).scalar_one()
            print(f"{table:22s}: {count:,}")
        except Exception as exc:
            check(f"Database table {table} accessible", False, str(exc))

    db_expected = {
        "dim_league": 2,
        "dim_team": 55,
        "dim_venue": 274,
        "fact_match": 9792,
        "fact_goal": 27982,
        "rejected_goal": 1,
        "table_validation": 576,
        "elo_rating": 19584,
        "sim_results": 1728,
    }

    for table, expected in db_expected.items():
        try:
            actual = conn.execute(
                text(f'SELECT COUNT(*) FROM "{table}"')
            ).scalar_one()
            check(
                f"Database count: {table}",
                actual == expected,
                f"actual={actual}, expected={expected}"
            )
        except Exception as exc:
            check(f"Database count: {table}", False, str(exc))

    mismatch_count = conn.execute(text("""
        SELECT COUNT(*)
        FROM table_validation
        WHERE points_diff <> 0
           OR official_goals_for <> computed_goals_for
           OR official_goals_against <> computed_goals_against
           OR official_won <> computed_won
           OR official_draw <> computed_draw
           OR official_lost <> computed_lost
    """)).scalar_one()

    check(
        "Standings reconciliation has zero mismatches",
        mismatch_count == 0,
        str(mismatch_count)
    )

    provenance = conn.execute(text("""
        SELECT standings_source, COUNT(*)
        FROM table_validation
        GROUP BY standings_source
        ORDER BY standings_source
    """)).fetchall()

    print("\nStandings provenance:")
    for row in provenance:
        print(f"  {row[0]}: {row[1]}")

# --------------------------------------------------
# 8. DATA PROFILING
# --------------------------------------------------

print("\n[8] DATA PROFILING")

for name in ("matches", "goals", "standings"):
    if name not in dfs:
        continue
    df = dfs[name]
    print(f"\n{name.upper()} NUMERIC PROFILE")
    numeric = df.select_dtypes(include="number")
    if not numeric.empty:
        print(numeric.describe().round(2).to_string())

if "matches" in dfs:
    m = dfs["matches"]
    if {"league_shortcut", "season_start_year"}.issubset(m.columns):
        groups = m.groupby(
            ["league_shortcut", "season_start_year"]
        ).size()
        print("\nMatches per league-season:")
        print(groups.to_string())
        check(
            "Every league-season has 306 matches",
            len(groups) == 32 and (groups == 306).all(),
            f"groups={len(groups)}"
        )

# --------------------------------------------------
# 9. FINAL REPORT
# --------------------------------------------------

print("\n" + "=" * 65)
print("FINAL DATA QUALITY AUDIT SUMMARY")
print("=" * 65)
print(f"PASS     : {passed}")
print(f"FAIL     : {failed}")
print(f"REVIEW   : {warnings}")

if failed == 0:
    print("\nNO AUTOMATIC CHECKS FAILED.")
    print("Review all REVIEW items before declaring the audit complete.")
else:
    print("\nDATA QUALITY ISSUES REQUIRE INVESTIGATION.")

print("=" * 65)
