import json
from pathlib import Path

RAW_DIR = Path("data/raw/matches")

print("\n========== SUSPICIOUS RAW GOALS ==========\n")

for file_path in sorted(RAW_DIR.glob("*.json")):

    with file_path.open("r", encoding="utf-8-sig") as f:
        data = json.load(f)

    if isinstance(data, dict):
        data = data.get("value", [])

    for match in data:

        goals = match.get("goals") or []

        suspicious = []

        for goal in goals:

            minute = goal.get("matchMinute")
            home = goal.get("scoreTeam1")
            away = goal.get("scoreTeam2")

            high_minute = (
                isinstance(minute, (int, float)) and minute > 120
            )

            zero_score_placeholder = (
                home == 0 and away == 0 and
                not goal.get("goalGetterName") and
                not goal.get("scoringTeamId")
            )

            null_score_placeholder = (
                home is None and away is None and
                minute is None and
                not goal.get("goalGetterName") and
                not goal.get("scoringTeamId")
            )

            if high_minute or zero_score_placeholder or null_score_placeholder:
                suspicious.append(goal)

        if suspicious:

            print(f"\nFILE: {file_path.name}")
            print(f"MATCH: {match.get('matchID')}")
            print(
                f"{match.get('team1', {}).get('teamName')} "
                f"vs {match.get('team2', {}).get('teamName')}"
            )
            print(f"FINISHED: {match.get('matchIsFinished')}")

            print("\nMATCH RESULTS:")
            print(json.dumps(
                match.get("matchResults", []),
                indent=2,
                ensure_ascii=False
            ))

            print("\nGOALS:")
            for goal in suspicious:
                print(json.dumps(
                    goal,
                    indent=2,
                    ensure_ascii=False
                ))

print("\n========== INVESTIGATION COMPLETED ==========")
