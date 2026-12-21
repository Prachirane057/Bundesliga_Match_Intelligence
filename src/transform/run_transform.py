from pathlib import Path

import pandas as pd

from src.transform.common import (
    get_match_files,
    load_json_file
)

from src.transform.match_transform import transform_matches
from src.transform.goal_transform import transform_goals
from src.transform.standings_transform import transform_standings
from src.transform.team_transform import transform_teams
from src.transform.venue_transform import transform_venues


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


def transform_leagues():

    records = {}

    for file_path in get_match_files():

        matches = load_json_file(file_path)

        for match in matches:

            shortcut = match.get("leagueShortcut")

            if shortcut:

                records[shortcut] = {
                    "league_shortcut": shortcut,
                    "league_name": match.get("leagueName"),
                    "tier": 1 if shortcut == "bl1" else 2
                }

    df = pd.DataFrame(list(records.values()))

    if set(df["league_shortcut"]) != {"bl1", "bl2"}:
        raise ValueError("Expected both bl1 and bl2 leagues.")

    return df


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n========== TRANSFORMATION STARTED ==========\n")

    goals, rejected_goals = transform_goals()

    # Transform matches once and reuse the same data for standings.
    matches = transform_matches()

    standings = transform_standings(matches)

    datasets = {
        "leagues": transform_leagues(),
        "teams": transform_teams(),
        "venues": transform_venues(),
        "matches": matches,
        "goals": goals,
        "standings": standings,
        "rejected_goals": rejected_goals
    }

    expected_counts = {
        "leagues": 2,
        "matches": 9792,
        "standings": 576,
        "goals": 27982,
        "rejected_goals": 1
    }

    for name, df in datasets.items():

        output_path = OUTPUT_DIR / f"{name}.csv"

        df.to_csv(output_path, index=False, encoding="utf-8-sig")

        print(f"{name}: {len(df):,} records")
        print(f"Saved: {output_path}")

        if name in expected_counts:

            expected = expected_counts[name]

            if len(df) != expected:
                raise ValueError(
                    f"{name}: expected {expected}, got {len(df)}"
                )

    print("\n========== TRANSFORMATION COMPLETED ==========")


if __name__ == "__main__":
    main()
