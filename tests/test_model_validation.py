from datetime import datetime, timezone
import math

import pandas as pd
import pytest

from src.models.elo_model import (
    build_elo_history,
    expected_home_score,
    outcome_probabilities,
)
from src.models.evaluate_elo import calculate_metrics
from src.models.run_simulation import simulate_snapshot


def test_elo_probabilities_and_evaluation_metrics():
    expected = expected_home_score(80)
    probabilities = outcome_probabilities(expected, 0.25)

    assert sum(probabilities) == pytest.approx(1.0)
    assert all(0 <= probability <= 1 for probability in probabilities)

    metrics = calculate_metrics(
        [{"actual_index": 0, "probabilities": (0.7, 0.2, 0.1)}],
        "probabilities",
    )

    assert metrics["log_loss"] == pytest.approx(-math.log(0.7))
    assert metrics["multiclass_brier_score"] == pytest.approx(0.14)
    assert metrics["accuracy"] == 1.0

    with pytest.raises(ValueError, match="do not sum to one"):
        calculate_metrics(
            [{"actual_index": 0, "probabilities": (0.7, 0.2, 0.2)}],
            "probabilities",
        )


def test_elo_history_uses_same_kickoff_snapshot_and_zero_sum_updates():
    kickoff = datetime(2024, 1, 1, tzinfo=timezone.utc)
    matches = [
        {
            "match_id": 1,
            "kickoff_utc": kickoff,
            "home_team_id": 1,
            "away_team_id": 2,
            "home_goals_ft": 2,
            "away_goals_ft": 0,
        },
        {
            "match_id": 2,
            "kickoff_utc": kickoff,
            "home_team_id": 3,
            "away_team_id": 4,
            "home_goals_ft": 0,
            "away_goals_ft": 1,
        },
        {
            "match_id": 3,
            "kickoff_utc": datetime(2024, 1, 8, tzinfo=timezone.utc),
            "home_team_id": 1,
            "away_team_id": 3,
            "home_goals_ft": 1,
            "away_goals_ft": 1,
        },
    ]

    history, predictions = build_elo_history(
        matches,
        k_factor=35,
        home_bonus=80,
        draw_rate=0.25,
    )

    first_match = [row for row in history if row["match_id"] == 1]
    same_kickoff_match = [row for row in history if row["match_id"] == 2]
    later_match = [row for row in history if row["match_id"] == 3]

    assert [row["rating_before"] for row in first_match] == [1500, 1500]
    assert [row["rating_before"] for row in same_kickoff_match] == [1500, 1500]
    assert later_match[0]["rating_before"] == first_match[0]["rating_after"]
    assert later_match[1]["rating_before"] == same_kickoff_match[0]["rating_after"]
    assert len({(row["team_id"], row["match_id"]) for row in history}) == 6
    for match_id in (1, 2, 3):
        changes = [
            row["rating_after"] - row["rating_before"]
            for row in history
            if row["match_id"] == match_id
        ]
        assert sum(changes) == pytest.approx(0.0, abs=2e-8)
    assert len(predictions) == len(matches)


def test_monte_carlo_snapshot_is_reproducible_and_ignores_future_scores():
    fixtures = []
    team_names = {team_id: f"Team {team_id}" for team_id in range(1, 19)}

    for index, home_team in enumerate(range(1, 18, 2)):
        away_team = home_team + 1
        fixtures.extend([
            {
                "match_id": 100 + index,
                "league_shortcut": "bl1",
                "season_start_year": 2024,
                "matchday": 10,
                "home_team_id": home_team,
                "away_team_id": away_team,
                "home_goals_ft": 2,
                "away_goals_ft": 1,
                "is_finished": True,
            },
            {
                "match_id": 200 + index,
                "league_shortcut": "bl1",
                "season_start_year": 2024,
                "matchday": 11,
                "home_team_id": away_team,
                "away_team_id": home_team,
                "home_goals_ft": 0,
                "away_goals_ft": 0,
                "is_finished": True,
            },
        ])

    matches = pd.DataFrame(fixtures)
    original = simulate_snapshot(
        matches, "bl1", 2024, 10, team_names
    )
    repeated = simulate_snapshot(
        matches, "bl1", 2024, 10, team_names
    )
    changed_future_scores = matches.copy()
    changed_future_scores.loc[
        changed_future_scores["matchday"] > 10,
        ["home_goals_ft", "away_goals_ft"],
    ] = [99, 0]
    no_future_leak = simulate_snapshot(
        changed_future_scores, "bl1", 2024, 10, team_names
    )

    assert original == repeated == no_future_leak
    assert len(original) == 18
    assert {row["n_sims"] for row in original} == {10_000}
    assert sum(row["p_title"] for row in original) == pytest.approx(1.0)
    assert sum(row["p_top4"] for row in original) == pytest.approx(4.0)
    assert sum(row["p_relegation"] for row in original) == pytest.approx(3.0)
