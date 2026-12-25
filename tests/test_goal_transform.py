from pathlib import Path

from src.transform import goal_transform


def test_transform_goals_rejects_empty_zero_score_placeholder(monkeypatch):
    placeholder = {
        "goalID": 1,
        "scoreTeam1": 0,
        "scoreTeam2": 0,
        "matchMinute": None,
        "goalGetterID": 0,
        "goalGetterName": "",
        "scoringTeamId": None,
    }
    valid_goal = {
        "goalID": 2,
        "scoreTeam1": 0,
        "scoreTeam2": 1,
        "matchMinute": 61,
        "goalGetterID": 10,
        "goalGetterName": "Scorer",
        "scoringTeamId": 20,
    }

    monkeypatch.setattr(
        goal_transform,
        "get_match_files",
        lambda: [Path("fixture.json")],
    )
    monkeypatch.setattr(
        goal_transform,
        "load_json_file",
        lambda _: [{"matchID": 100, "goals": [placeholder, valid_goal]}],
    )

    goals, rejected = goal_transform.transform_goals()

    assert goals["goal_id"].tolist() == [2]
    assert rejected["goal_id"].tolist() == [1]
    assert "Incomplete API placeholder" in rejected.iloc[0]["reason"]
