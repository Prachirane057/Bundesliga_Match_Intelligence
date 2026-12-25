def has_meaningful_goal_metadata(
    minute,
    scorer_id,
    scorer_name,
    scoring_team_id,
    is_penalty,
    is_own_goal,
    is_overtime,
    comment,
):
    return (
        minute is not None
        or scorer_id is not None
        or (scorer_name is not None and str(scorer_name).strip(" ") != "")
        or scoring_team_id is not None
        or bool(is_penalty)
        or bool(is_own_goal)
        or bool(is_overtime)
        or (comment is not None and str(comment).strip(" ") != "")
    )


def is_empty_zero_zero_placeholder(
    score_home_after,
    score_away_after,
    minute,
    scorer_id,
    scorer_name,
    scoring_team_id,
    is_penalty,
    is_own_goal,
    is_overtime,
    comment,
):
    return (
        score_home_after == 0
        and score_away_after == 0
        and not has_meaningful_goal_metadata(
            minute,
            scorer_id,
            scorer_name,
            scoring_team_id,
            is_penalty,
            is_own_goal,
            is_overtime,
            comment,
        )
    )


def empty_goal_placeholder_sql(alias=""):
    prefix = f"{alias}." if alias else ""
    return "\n    AND ".join((
        f"{prefix}minute IS NULL",
        f"{prefix}scorer_id IS NULL",
        f"NULLIF(BTRIM({prefix}scorer_name), '') IS NULL",
        f"{prefix}scoring_team_id IS NULL",
        f"{prefix}score_home_after = 0",
        f"{prefix}score_away_after = 0",
        f"{prefix}is_penalty IS NOT TRUE",
        f"{prefix}is_own_goal IS NOT TRUE",
        f"{prefix}is_overtime IS NOT TRUE",
        f"NULLIF(BTRIM({prefix}comment), '') IS NULL",
    ))
