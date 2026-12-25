import argparse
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
from src.quality.goal_placeholder_staging import (
    validate_transformation_frames,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


def build_datasets(write_attendance_report=True):
    goals, rejected_goals = transform_goals()

    matches = transform_matches(
        write_attendance_report=write_attendance_report
    )
    standings = transform_standings(matches)

    return {
        "leagues": transform_leagues(),
        "teams": transform_teams(),
        "venues": transform_venues(),
        "matches": matches,
        "goals": goals,
        "standings": standings,
        "rejected_goals": rejected_goals
    }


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


def main(output_dir=OUTPUT_DIR, write_attendance_report=True):
    output_dir = Path(output_dir)

    print("\n========== TRANSFORMATION STARTED ==========\n")

    datasets = build_datasets(
        write_attendance_report=write_attendance_report
    )

    expected_counts = {
        "leagues": 2,
        "teams": 55,
        "venues": 274,
        "matches": 9792,
        "standings": 576,
        "goals": 27929,
        "rejected_goals": 54,
    }

    for name, df in datasets.items():
        expected = expected_counts.get(name)
        if expected is not None and len(df) != expected:
            raise ValueError(
                f"{name}: expected {expected}, got {len(df)}"
            )

    validation = validate_transformation_frames(datasets)
    extracted_rows = sum(validation["row_counts"].values())
    print(f"Validated transformed datasets: {extracted_rows:,} rows")

    output_dir.mkdir(parents=True, exist_ok=True)
    for name, df in datasets.items():
        output_path = output_dir / f"{name}.csv"
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        print(f"{name}: {len(df):,} records")
        print(f"Saved: {output_path}")

    print("\n========== TRANSFORMATION COMPLETED ==========")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Transform raw Bundesliga data into validated CSVs."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Directory for fresh transformed CSV outputs.",
    )
    parser.add_argument(
        "--no-attendance-report",
        action="store_true",
        help="Do not update the attendance anomaly report.",
    )
    args = parser.parse_args()
    main(
        output_dir=args.output_dir,
        write_attendance_report=not args.no_attendance_report,
    )
