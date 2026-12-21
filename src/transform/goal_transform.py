import pandas as pd

from src.transform.common import (
    get_match_files,
    load_json_file,
    safe_int
)


def transform_goals():

    records = []
    rejected = []

    for file_path in get_match_files():

        matches = load_json_file(file_path)

        for match in matches:

            match_id = safe_int(match.get("matchID"))

            for goal in match.get("goals") or []:

                home_score = goal.get("scoreTeam1")
                away_score = goal.get("scoreTeam2")

                minute = goal.get("matchMinute")

                if minute is None:
                    minute = goal.get("minute")

                minute = safe_int(minute)

                if minute is not None and not (0 <= minute <= 130):

                    print(
                        "DQ WARNING: Invalid goal minute replaced with NULL | "
                        f"File: {file_path.name} | "
                        f"Match: {match_id} | "
                        f"Goal: {goal.get('goalID')} | "
                        f"Original minute: {minute}"
                    )

                    minute = None

                raw_scorer_id = goal.get("goalGetterID")
                scorer_id = safe_int(raw_scorer_id)

                scorer_name = goal.get("goalGetterName")
                scoring_team_id = goal.get("scoringTeamId")

                # Normalize unknown scorer IDs to NULL.
                if scorer_id == 0:
                    scorer_id = None

                # Reject only confirmed incomplete placeholders.
                is_placeholder = (
                    home_score is None
                    and away_score is None
                    and minute is None
                    and scorer_id is None
                    and not scorer_name
                    and scoring_team_id is None
                )

                if is_placeholder:

                    rejected.append({
                        "source_file": file_path.name,
                        "match_id": match_id,
                        "goal_id": safe_int(goal.get("goalID")),
                        "reason": (
                            "Incomplete API placeholder: no score, "
                            "minute, scorer or scoring team"
                        ),
                        "raw_goal": str(goal)
                    })

                    continue

                if home_score is None or away_score is None:

                    raise ValueError(
                        "Partially missing after-goal score found. "
                        f"File: {file_path.name}, "
                        f"Match ID: {match_id}, "
                        f"Goal ID: {goal.get('goalID')}, "
                        f"Raw goal: {goal}"
                    )

                records.append({
                    "goal_id": safe_int(goal.get("goalID")),
                    "match_id": match_id,
                    "minute": minute,
                    "scorer_id": scorer_id,
                    "scorer_name": scorer_name,
                    "score_home_after": safe_int(home_score),
                    "score_away_after": safe_int(away_score),
                    "scoring_team_id": safe_int(scoring_team_id),
                    "is_penalty": bool(goal.get("isPenalty", False)),
                    "is_own_goal": bool(goal.get("isOwnGoal", False)),
                    "is_overtime": bool(goal.get("isOvertime", False)),
                    "comment": goal.get("comment")
                })

    columns = [
        "goal_id",
        "match_id",
        "minute",
        "scorer_id",
        "scorer_name",
        "score_home_after",
        "score_away_after",
        "scoring_team_id",
        "is_penalty",
        "is_own_goal",
        "is_overtime",
        "comment"
    ]

    valid_df = pd.DataFrame(records, columns=columns)

    rejected_columns = [
        "source_file",
        "match_id",
        "goal_id",
        "reason",
        "raw_goal"
    ]

    rejected_df = pd.DataFrame(rejected, columns=rejected_columns)

    if not valid_df.empty:

        if valid_df["goal_id"].isna().any():
            raise ValueError("Valid goal record has missing goal ID.")

        if valid_df["goal_id"].duplicated().any():
            raise ValueError("Duplicate valid goal IDs found.")

        if valid_df["match_id"].isna().any():
            raise ValueError("Goal record has missing match ID.")

        if (valid_df["scorer_id"] == 0).any():
            raise ValueError("Unknown scorer ID 0 was not normalized.")

    return valid_df, rejected_df
