import json
from pathlib import Path

TARGET_GOAL_IDS = {
    26672, 26899, 27053, 27054, 27251, 27255,
    29798, 31566, 38969, 38972, 38973, 38978,
    38989, 38976, 38985, 4140
}

RAW_DIR = Path("data/raw/matches")

print("\n========== RAW GOAL RECORD INVESTIGATION ==========\n")

found = 0

for file_path in sorted(RAW_DIR.glob("*.json")):

    with file_path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)

    if isinstance(data, dict):
        data = data.get("value", [])

    for match in data:

        goals = match.get("goals") or []

        matching = [
            goal for goal in goals
            if goal.get("goalID") in TARGET_GOAL_IDS
        ]

        if not matching:
            continue

        for goal in matching:

            found += 1

            print(f"\nFILE: {file_path.name}")
            print(f"MATCH ID: {match.get('matchID')}")
            print(f"MATCH: {match.get('team1', {}).get('teamName')} "
                  f"vs {match.get('team2', {}).get('teamName')}")
            print("RAW GOAL:")
            print(json.dumps(goal, indent=2, ensure_ascii=False))

print(f"\nTotal matching raw goals found: {found}")
