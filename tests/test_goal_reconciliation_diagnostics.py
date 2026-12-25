from pathlib import Path

from src.transform import goal_transform


def test_zero_zero_score_snapshot_with_scorer_metadata_is_preserved(
    monkeypatch,
):
    source_goal = {
        "goalID": 134055,
        "scoreTeam1": 0,
        "scoreTeam2": 0,
        "matchMinute": 28,
        "goalGetterID": 19593,
        "goalGetterName": "M. Svanberg",
        "scoringTeamId": None,
    }

    monkeypatch.setattr(
        goal_transform,
        "get_match_files",
        lambda: [Path("fixture.json")],
    )
    monkeypatch.setattr(
        goal_transform,
        "load_json_file",
        lambda _: [{"matchID": 77340, "goals": [source_goal]}],
    )

    goals, rejected = goal_transform.transform_goals()

    assert goals["goal_id"].tolist() == [134055]
    assert goals.iloc[0]["score_home_after"] == 0
    assert goals.iloc[0]["score_away_after"] == 0
    assert rejected.empty
