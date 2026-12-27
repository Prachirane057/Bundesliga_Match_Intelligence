from collections import defaultdict
from itertools import groupby
from math import log

import numpy as np
from scipy.optimize import minimize


def expected_home_score(rating_difference):
    return 1.0 / (1.0 + 10.0 ** (-rating_difference / 400.0))


def goal_difference_multiplier(goal_difference, rating_difference):
    goal_difference = abs(int(goal_difference))

    if goal_difference == 0:
        return 1.0

    return log(goal_difference + 1.0) * (
        2.2 / (2.2 + 0.001 * abs(float(rating_difference)))
    )


def outcome_probabilities(expected_score, draw_rate):
    draw_rate = min(max(float(draw_rate), 0.0), 0.99)

    home = (1.0 - draw_rate) * float(expected_score)
    away = (1.0 - draw_rate) * (1.0 - float(expected_score))

    return home, draw_rate, away


def _outcome(home_goals, away_goals):
    if home_goals > away_goals:
        return 1.0, 0

    if home_goals < away_goals:
        return 0.0, 2

    return 0.5, 1


def build_elo_history(matches, k_factor, home_bonus, draw_rate):
    """
    Build two Elo records per match.

    Matches with identical kickoff timestamps use the same
    pre-match ratings. Their updates are applied afterwards.
    """

    ordered = sorted(
        matches,
        key=lambda m: (m["kickoff_utc"], int(m["match_id"]))
    )

    ratings = defaultdict(lambda: 1500.0)
    history = []
    predictions = []

    for kickoff, grouped_iter in groupby(
        ordered,
        key=lambda m: m["kickoff_utc"]
    ):
        group = list(grouped_iter)

        seen_teams = set()
        deltas = defaultdict(float)
        pending_rows = []

        for match in group:
            home_id = int(match["home_team_id"])
            away_id = int(match["away_team_id"])

            if home_id == away_id:
                raise ValueError(
                    f"Match {match['match_id']} has identical teams."
                )

            if home_id in seen_teams or away_id in seen_teams:
                raise ValueError(
                    f"A team appears in multiple matches at kickoff {kickoff}."
                )

            seen_teams.update((home_id, away_id))

            home_before = float(ratings[home_id])
            away_before = float(ratings[away_id])

            rating_difference = (
                home_before + float(home_bonus) - away_before
            )

            expected = expected_home_score(rating_difference)

            home_goals = int(match["home_goals_ft"])
            away_goals = int(match["away_goals_ft"])

            actual, outcome_index = _outcome(
                home_goals, away_goals
            )

            multiplier = goal_difference_multiplier(
                home_goals - away_goals,
                rating_difference
            )

            effective_k = float(k_factor) * multiplier

            delta = effective_k * (actual - expected)

            deltas[home_id] += delta
            deltas[away_id] -= delta

            pending_rows.append({
                "match_id": int(match["match_id"]),
                "home_team_id": home_id,
                "away_team_id": away_id,
                "home_before": home_before,
                "away_before": away_before,
                "home_after": home_before + delta,
                "away_after": away_before - delta,
                "effective_k": effective_k,
            })

            p_home, p_draw, p_away = outcome_probabilities(
                expected, draw_rate
            )

            predictions.append(
                (outcome_index, p_home, p_draw, p_away)
            )

        # Apply updates only after all matches at this kickoff
        # have used the same pre-match rating snapshot.
        for team_id, delta in deltas.items():
            ratings[team_id] += delta

        for row in pending_rows:
            history.append({
                "team_id": row["home_team_id"],
                "match_id": row["match_id"],
                "rating_before": round(row["home_before"], 8),
                "rating_after": round(row["home_after"], 8),
                "k_factor": round(row["effective_k"], 8),
            })

            history.append({
                "team_id": row["away_team_id"],
                "match_id": row["match_id"],
                "rating_before": round(row["away_before"], 8),
                "rating_after": round(row["away_after"], 8),
                "k_factor": round(row["effective_k"], 8),
            })

    return history, predictions


def get_project_elo_parameters(training_matches):
    """
    Return the project-selected Elo parameters and their training loss.

    The selected values are fixed model settings, not values chosen by
    an implementation grid search in this function.
    """

    if not training_matches:
        raise ValueError("No training matches supplied.")

    draw_rate = sum(
        1 for match in training_matches
        if int(match["home_goals_ft"]) ==
           int(match["away_goals_ft"])
    ) / len(training_matches)

    k_factor = 14
    home_bonus = 60

    _, predictions = build_elo_history(
        training_matches,
        k_factor,
        home_bonus,
        draw_rate
    )

    loss = 0.0
    for actual_index, p_home, p_draw, p_away in predictions:
        probabilities = (p_home, p_draw, p_away)
        probability = max(probabilities[actual_index], 1e-12)
        loss -= log(probability)

    mean_log_loss = loss / len(predictions)

    return {
        "k_factor": k_factor,
        "home_bonus": home_bonus,
        "draw_rate": float(draw_rate),
        "training_log_loss": float(mean_log_loss),
        "training_matches": len(training_matches),
        "training_seasons": "2010-2018",
    }


# Compatibility alias for callers using the previous function name.
fit_elo_parameters = get_project_elo_parameters


def fit_outcome_calibration(
    training_matches, k_factor, home_bonus, draw_rate
):
    history, _ = build_elo_history(
        training_matches,
        k_factor,
        home_bonus,
        draw_rate
    )
    ratings = {
        (int(row["team_id"]), int(row["match_id"])): float(
            row["rating_before"]
        )
        for row in history
    }

    features = []
    outcomes = []

    for match in training_matches:
        match_id = int(match["match_id"])
        home_id = int(match["home_team_id"])
        away_id = int(match["away_team_id"])
        difference = (
            ratings[(home_id, match_id)]
            + float(home_bonus)
            - ratings[(away_id, match_id)]
        )
        features.append([1.0, difference / 400.0, abs(difference) / 400.0])

        home_goals = int(match["home_goals_ft"])
        away_goals = int(match["away_goals_ft"])
        if home_goals > away_goals:
            outcomes.append(0)
        elif home_goals == away_goals:
            outcomes.append(1)
        else:
            outcomes.append(2)

    features = np.asarray(features, dtype=float)
    outcomes = np.asarray(outcomes, dtype=int)

    def softmax(logits):
        shifted = logits - logits.max(axis=1, keepdims=True)
        exponentials = np.exp(shifted)
        return exponentials / exponentials.sum(axis=1, keepdims=True)

    def objective(flat_coefficients):
        coefficients = flat_coefficients.reshape(3, 3).T
        probabilities = softmax(features @ coefficients)
        log_loss = -np.log(
            np.maximum(
                probabilities[np.arange(len(outcomes)), outcomes],
                1e-15
            )
        ).mean()
        regularization = 0.0001 * np.sum(coefficients[1:] ** 2)
        return log_loss + regularization

    result = minimize(
        objective,
        np.zeros(9),
        method="BFGS",
        options={"maxiter": 500}
    )

    if not result.success:
        raise ValueError(
            f"Outcome calibration fitting failed: {result.message}"
        )

    coefficients = result.x.reshape(3, 3).T
    return {
        "features": ["intercept", "rating_difference_400", "abs_rating_difference_400"],
        "classes": ["home", "draw", "away"],
        "coefficients": coefficients.tolist(),
    }


def calibrated_outcome_probabilities(
    calibration, rating_difference
):
    coefficients = np.asarray(
        calibration["coefficients"],
        dtype=float
    )
    features = np.asarray([
        1.0,
        float(rating_difference) / 400.0,
        abs(float(rating_difference)) / 400.0
    ])
    logits = features @ coefficients
    logits -= logits.max()
    probabilities = np.exp(logits)
    probabilities /= probabilities.sum()
    return tuple(float(probability) for probability in probabilities)
