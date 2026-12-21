from collections import Counter, defaultdict

from src.transform.common import (
    get_match_files,
    load_json_file
)


total_goals = 0
missing_home = 0
missing_away = 0
missing_both = 0

missing_by_file = Counter()
field_patterns = Counter()
examples = []

for file_path in get_match_files():

    matches = load_json_file(file_path)

    for match in matches:

        for goal in match.get("goals") or []:

            total_goals += 1

            home_score = goal.get("scoreTeam1")
            away_score = goal.get("scoreTeam2")

            missing_h = home_score is None or home_score == ""
            missing_a = away_score is None or away_score == ""

            if missing_h:
                missing_home += 1

            if missing_a:
                missing_away += 1

            if missing_h and missing_a:
                missing_both += 1

            if missing_h or missing_a:

                missing_by_file[file_path.name] += 1

                field_patterns[
                    (
                        tuple(sorted(goal.keys())),
                        missing_h,
                        missing_a
                    )
                ] += 1

                if len(examples) < 30:

                    examples.append({
                        "file": file_path.name,
                        "match_id": match.get("matchID"),
                        "match_date": match.get("matchDateTime"),
                        "goal_id": goal.get("goalID"),
                        "goal_data": goal
                    })


print("\n========== GOAL SCORE DIAGNOSTIC ==========\n")

print("Total goal records:", total_goals)
print("Missing home after-goal score:", missing_home)
print("Missing away after-goal score:", missing_away)
print("Missing both scores:", missing_both)

print("\n========== FILES WITH MISSING SCORES ==========\n")

for filename, count in missing_by_file.most_common():
    print(f"{filename}: {count} affected goals")

print("\n========== ACTUAL MISSING RECORDS ==========\n")

for item in examples:

    print("\nFile:", item["file"])
    print("Match ID:", item["match_id"])
    print("Match date:", item["match_date"])
    print("Goal ID:", item["goal_id"])
    print("Raw goal object:", item["goal_data"])

print("\n========== DIAGNOSTIC COMPLETE ==========")
