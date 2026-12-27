import json
from pathlib import Path

import pandas as pd

from src.models.elo_model import build_elo_history


ROOT = Path(__file__).resolve().parents[1]
MATCHES_FILE = ROOT / "data" / "processed" / "matches.csv"
PARAMETERS_FILE = ROOT / "data" / "processed" / "elo_model_parameters.json"


def test_core_match_kpis_match_processed_source():
    matches = pd.read_csv(MATCHES_FILE)
    finished = matches[matches["is_finished"] == True]

    assert len(finished) == 9792
    assert int(
        finished["home_goals_ft"].sum()
        + finished["away_goals_ft"].sum()
    ) == 28506
    assert int((finished["home_goals_ft"] > finished["away_goals_ft"]).sum()) == 4311
    assert int((finished["home_goals_ft"] == finished["away_goals_ft"]).sum()) == 2543
    assert int((finished["home_goals_ft"] < finished["away_goals_ft"]).sum()) == 2938
    assert (
        (finished["home_goals_ft"] > finished["away_goals_ft"]).sum()
        + (finished["home_goals_ft"] == finished["away_goals_ft"]).sum()
        + (finished["home_goals_ft"] < finished["away_goals_ft"]).sum()
    ) == len(finished)


def test_representative_league_and_team_kpis_match_processed_source():
    matches = pd.read_csv(MATCHES_FILE)
    bl2_2025 = matches[
        (matches["league_shortcut"] == "bl2")
        & (matches["season_start_year"] == 2025)
        & (matches["is_finished"] == True)
    ]

    assert len(bl2_2025) == 306
    assert int(bl2_2025["home_goals_ft"].sum()
               + bl2_2025["away_goals_ft"].sum()) == 897
    assert int((bl2_2025["home_goals_ft"] > bl2_2025["away_goals_ft"]).sum()) == 141
    assert int((bl2_2025["home_goals_ft"] == bl2_2025["away_goals_ft"]).sum()) == 74
    assert int((bl2_2025["home_goals_ft"] < bl2_2025["away_goals_ft"]).sum()) == 91

    team_matches = matches[
        ((matches["home_team_id"] == 76)
         | (matches["away_team_id"] == 76))
        & (matches["is_finished"] == True)
    ].copy()
    team_goals_for = team_matches.apply(
        lambda row: row["home_goals_ft"]
        if row["home_team_id"] == 76
        else row["away_goals_ft"],
        axis=1,
    )
    team_goals_against = team_matches.apply(
        lambda row: row["away_goals_ft"]
        if row["home_team_id"] == 76
        else row["home_goals_ft"],
        axis=1,
    )

    assert len(team_matches) == 408
    assert int((team_goals_for > team_goals_against).sum()) == 145
    assert int((team_goals_for == team_goals_against).sum()) == 112
    assert int((team_goals_for < team_goals_against).sum()) == 151
    assert int(team_goals_for.sum()) == 561
    assert int(team_goals_against.sum()) == 557
    assert int(
        3 * (team_goals_for > team_goals_against).sum()
        + (team_goals_for == team_goals_against).sum()
    ) == 547


def test_elo_history_recalculates_all_rows_and_latest_kaiserslautern_match():
    matches = pd.read_csv(MATCHES_FILE)
    finished = matches[matches["is_finished"] == True].to_dict("records")
    parameters = json.loads(PARAMETERS_FILE.read_text(encoding="utf-8"))

    history, _ = build_elo_history(
        finished,
        parameters["k_factor"],
        parameters["home_bonus"],
        parameters["draw_rate"],
    )

    assert len(history) == 19584
    assert len({
        (row["team_id"], row["match_id"])
        for row in history
    }) == 19584

    kaiserslautern = [
        row for row in history
        if row["team_id"] == 76 and row["match_id"] == 78245
    ]
    assert kaiserslautern == [{
        "team_id": 76,
        "match_id": 78245,
        "rating_before": 1466.69711511,
        "rating_after": 1472.18675114,
        "k_factor": 9.46242852,
    }]
