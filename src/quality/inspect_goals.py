
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
file_path = PROJECT_DIR / "data" / "raw" / "matches" / "bl1_2024.json"

with open(file_path, "r", encoding="utf-8-sig") as file:
    matches = json.load(file)

for match in matches:
    goals = match.get("goals")

    if goals:
        print("Match ID:", match.get("matchID"))
        print("\nGoal records:")
        print(json.dumps(goals, indent=4, ensure_ascii=False))
        break
else:
    print("No goal records found in this file.")
