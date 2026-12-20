
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]

MATCH_DIR = PROJECT_DIR / "data" / "raw" / "matches"
STANDINGS_DIR = PROJECT_DIR / "data" / "raw" / "standings"


def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as file:
        data = json.load(file)

    # Some API responses wrap the match list inside "value"
    if isinstance(data, dict) and isinstance(data.get("value"), list):
        data = data["value"]

    return data


print("\n" + "=" * 100)
print("BUNDESLIGA DATASET AUDIT")
print("=" * 100)

print(
    f"{'League':<8} {'Season':<8} {'Matches':<10} "
    f"{'Finished':<10} {'Teams':<8} {'Standings':<12} {'Status'}"
)
print("-" * 100)

total_matches = 0
total_finished = 0
total_standings = 0
issues = []

for league in ["bl1", "bl2"]:
    for season in range(2010, 2026):

        match_file = MATCH_DIR / f"{league}_{season}.json"

        possible_standings = [
            STANDINGS_DIR / f"{league}_{season}_standings.json",
            STANDINGS_DIR / f"{league}_{season}.json",
        ]

        standings_file = next(
            (p for p in possible_standings if p.exists()),
            None
        )

        if not match_file.exists():
            issues.append(f"Missing match file: {match_file.name}")
            print(
                f"{league:<8} {season:<8} {'-':<10} "
                f"{'-':<10} {'-':<8} {'-':<12} MISSING MATCH FILE"
            )
            continue

        try:
            matches = load_json(match_file)

            if not isinstance(matches, list):
                raise ValueError("Match JSON is not a list")

            finished = sum(
                1 for match in matches
                if match.get("matchIsFinished") is True
            )

            teams = set()

            for match in matches:
                for side in ["team1", "team2"]:
                    team = match.get(side) or {}
                    if team.get("teamId") is not None:
                        teams.add(team["teamId"])

            standings_count = 0

            if standings_file:
                standings = load_json(standings_file)

                if isinstance(standings, list):
                    standings_count = len(standings)
                    total_standings += standings_count
                else:
                    issues.append(
                        f"Invalid standings structure: {standings_file.name}"
                    )
            else:
                issues.append(f"Missing standings: {league}_{season}")

            total_matches += len(matches)
            total_finished += finished

            status = "OK"

            if len(matches) != 306:
                status = "CHECK MATCH COUNT"
                issues.append(
                    f"{league}_{season}: {len(matches)} matches"
                )

            if finished != len(matches):
                status = "CHECK UNFINISHED"
                issues.append(
                    f"{league}_{season}: "
                    f"{len(matches) - finished} unfinished"
                )

            if len(teams) != 18:
                status = "CHECK TEAM COUNT"
                issues.append(
                    f"{league}_{season}: {len(teams)} teams"
                )

            if standings_count != 18:
                status = "CHECK STANDINGS"
                issues.append(
                    f"{league}_{season}: "
                    f"{standings_count} standings records"
                )

            print(
                f"{league:<8} {season:<8} {len(matches):<10} "
                f"{finished:<10} {len(teams):<8} "
                f"{standings_count:<12} {status}"
            )

        except (json.JSONDecodeError, OSError, ValueError) as error:
            issues.append(f"{league}_{season}: {error}")

            print(
                f"{league:<8} {season:<8} {'ERROR':<10} "
                f"{'-':<10} {'-':<8} {'-':<12} ERROR"
            )


print("\n" + "=" * 100)
print("AUDIT SUMMARY")
print("=" * 100)

print("Total matches:", total_matches)
print("Total finished matches:", total_finished)
print("Total standings records:", total_standings)
print("Total issues:", len(issues))

if issues:
    print("\nISSUES FOUND:")
    for issue in issues:
        print("-", issue)
else:
    print("\nAll datasets passed the initial structural checks!")
