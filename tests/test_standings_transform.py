import pandas as pd
import pytest

from src.quality.goal_placeholder_staging import (
    validate_transformation_frames,
)
from src.transform.run_transform import build_datasets
from src.transform.standings_transform import (
    calculate_match_standings,
    validate_official_standings,
)


def test_computed_standings_derive_points_and_match_totals():
    matches = pd.DataFrame([
        {
            "match_id": 1,
            "league_shortcut": "bl1",
            "season_start_year": 2024,
            "home_team_id": 1,
            "away_team_id": 2,
            "home_goals_ft": 2,
            "away_goals_ft": 0,
            "is_finished": True,
        },
        {
            "match_id": 2,
            "league_shortcut": "bl1",
            "season_start_year": 2024,
            "home_team_id": 2,
            "away_team_id": 3,
            "home_goals_ft": 1,
            "away_goals_ft": 1,
            "is_finished": True,
        },
        {
            "match_id": 3,
            "league_shortcut": "bl1",
            "season_start_year": 2024,
            "home_team_id": 1,
            "away_team_id": 3,
            "home_goals_ft": 0,
            "away_goals_ft": 1,
            "is_finished": False,
        },
    ])

    result = calculate_match_standings(matches).set_index("team_id")

    assert result.loc[1, "computed_points"] == 3
    assert result.loc[1, "computed_matches"] == 1
    assert result.loc[2, "computed_points"] == 1
    assert result.loc[2, "computed_draw"] == 1
    assert result.loc[3, "computed_points"] == 1
    assert result.loc[3, "computed_goals_for"] == 1


def test_computed_standings_reject_missing_or_null_match_inputs():
    with pytest.raises(ValueError, match="missing standings fields"):
        calculate_match_standings(pd.DataFrame([{"match_id": 1}]))

    matches = pd.DataFrame([{
        "match_id": 1,
        "league_shortcut": "bl1",
        "season_start_year": 2024,
        "home_team_id": 1,
        "away_team_id": 2,
        "home_goals_ft": None,
        "away_goals_ft": 0,
        "is_finished": True,
    }])
    with pytest.raises(ValueError, match="contain NULL standings inputs"):
        calculate_match_standings(matches)


def test_official_standings_reject_missing_and_null_source_fields():
    with pytest.raises(ValueError, match="Missing official standings source"):
        validate_official_standings(pd.DataFrame([{
            "league_shortcut": "bl1",
            "season_start_year": 2024,
            "team_id": 1,
        }]))

    row = {
        "league_shortcut": "bl1",
        "season_start_year": 2024,
        "team_id": 1,
        "official_points": None,
        "official_goals_for": 0,
        "official_goals_against": 0,
        "official_goal_difference": 0,
        "official_matches": 0,
        "official_won": 0,
        "official_draw": 0,
        "official_lost": 0,
    }
    with pytest.raises(ValueError, match="NULL source values"):
        validate_official_standings(pd.DataFrame([row]))


def test_full_transformation_populates_correct_standings_and_row_total():
    datasets = build_datasets(write_attendance_report=False)
    validation = validate_transformation_frames(datasets)
    standings = datasets["standings"]

    assert sum(validation["row_counts"].values()) == 38682
    assert standings["computed_points"].notna().all()
    assert standings["points_diff"].notna().all()
    assert (
        standings["points_diff"]
        == standings["official_points"] - standings["computed_points"]
    ).all()
    reconstructed = standings[
        (standings["league_shortcut"] == "bl2")
        & (standings["season_start_year"] == 2010)
    ]
    assert len(reconstructed) == 18
    assert (reconstructed["points_diff"] == 0).all()


def test_all_load_input_rows_are_counted_including_rejections(tmp_path):
    from src.load.load_data import LOAD_CONFIG, read_load_inputs

    row_counts = {
        "leagues.csv": 2,
        "teams.csv": 55,
        "venues.csv": 274,
        "matches.csv": 9792,
        "goals.csv": 27929,
        "standings.csv": 576,
        "rejected_goals.csv": 54,
    }
    key_columns = {
        "leagues.csv": ["league_shortcut"],
        "teams.csv": ["team_id"],
        "venues.csv": ["venue_id"],
        "matches.csv": ["match_id"],
        "goals.csv": ["goal_id"],
        "standings.csv": [
            "league_shortcut", "season_start_year", "team_id"
        ],
        "rejected_goals.csv": ["goal_id"],
    }
    for csv_name, count in row_counts.items():
        rows = []
        for index in range(count):
            row = {}
            for key in key_columns[csv_name]:
                if key == "league_shortcut":
                    row[key] = "bl1" if index == 0 else "bl2"
                elif key == "season_start_year":
                    row[key] = 2024
                else:
                    row[key] = index
            rows.append(row)
        pd.DataFrame(rows).to_csv(
            tmp_path / csv_name,
            index=False,
        )

    metrics = {"rows_extracted": 0}
    loaded = read_load_inputs(tmp_path, metrics, load_config=LOAD_CONFIG)

    assert sum(len(records) for records in loaded.values()) == 38682
    assert metrics["rows_extracted"] == 38682
